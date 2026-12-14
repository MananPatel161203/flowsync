import asyncio
import logging
import os
import uuid
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .store import Store

STATIC=Path(__file__).parent/'static'
Source=Literal['orders','payments','inventory']
Status=Literal['queued','retrying','success','failed']
Mode=Literal['normal','transient','permanent']

class Payload(BaseModel):
    customer: str = Field(min_length=1,max_length=100)
    amount_cents: int = Field(ge=0,le=100000000)
    currency: Literal['USD','usd','EUR','eur','INR','inr','GBP','gbp']='USD'

class Event(BaseModel):
    source: Source
    external_id: str = Field(min_length=1,max_length=100)
    payload: Payload
    mode: Mode='normal'

def create_app(db_path=None, run_worker=True):
    store=Store(db_path or os.getenv('FLOWSYNC_DB','data/flowsync.db'))
    async def worker():
        while True:
            try:
                processed=await asyncio.to_thread(store.process_one)
                if not processed: await asyncio.sleep(.2)
            except Exception:
                logging.exception('Queue worker error')
                await asyncio.sleep(1)

    @asynccontextmanager
    async def lifespan(app):
        store.init()
        task=asyncio.create_task(worker()) if run_worker else None
        try: yield
        finally:
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError): await task

    app=FastAPI(title='FlowSync',version='1.0.0',lifespan=lifespan)
    app.state.store=store
    app.mount('/static',StaticFiles(directory=STATIC),name='static')

    @app.get('/',include_in_schema=False)
    def home(): return FileResponse(STATIC/'index.html')

    @app.get('/health')
    def health():
        store.stats()
        return {'status':'healthy','database':'reachable'}

    @app.post('/api/events',status_code=202)
    def submit(event:Event):
        result,created=store.submit(event.source,event.external_id,event.payload.model_dump(),event.mode)
        return JSONResponse({'id':result['id'],'status':result['status'],'duplicate':not created},status_code=202 if created else 200)

    @app.get('/api/events')
    def events(status:Status|None=None,source:Source|None=None,limit:int=Query(100,ge=1,le=500)):
        return store.list_events(status,source,limit)

    @app.get('/api/events/{eid}')
    def detail(eid:str):
        result=store.detail(eid)
        if result is None: raise HTTPException(404,'Event not found')
        return result

    @app.post('/api/events/{eid}/replay',status_code=202)
    def replay(eid:str):
        result=store.replay(eid)
        if result=='missing': raise HTTPException(404,'Event not found')
        if result=='conflict': raise HTTPException(409,'Only failed events can be replayed')
        return {'id':eid,'status':'queued'}

    @app.get('/api/stats')
    def stats(): return store.stats()

    @app.post('/api/demo',status_code=202)
    def demo():
        batch=uuid.uuid4().hex[:8]
        for i in range(12):
            store.submit(['orders','payments','inventory'][i%3],f'DEMO-{batch}-{i+1:02}',{'customer':f'Customer {i+1}','amount_cents':(i+1)*1250,'currency':'usd'},'permanent' if i==10 else 'transient' if i in (3,7) else 'normal')
        return {'accepted':12,'expected_failures':1,'expected_retries':2}
    return app

app=create_app()
