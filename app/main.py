import asyncio
import csv
import io
import secrets
import logging
import os
import uuid
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, Query, Depends, APIRouter, Security
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.security import APIKeyHeader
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

class BulkEvents(BaseModel):
    events: list[Event] = Field(min_length=1, max_length=100)


def csv_safe(value):
    # Prevent spreadsheet formula execution when user-supplied text is exported.
    if isinstance(value, str) and (value.lstrip().startswith(('=', '+', '-', '@')) or value.startswith(('\t', '\r', '\n'))):
        return "'" + value
    return value


def create_app(db_path=None, run_worker=True, api_key=None):
    # Empty key = local demo mode. Explicit empty string makes tests independent of env.
    configured_key = os.getenv('FLOWSYNC_API_KEY', '') if api_key is None else api_key
    if os.getenv('FLOWSYNC_REQUIRE_KEY', '').lower() in ('1', 'true', 'yes') and not configured_key.strip():
        raise RuntimeError('FLOWSYNC_API_KEY is required in protected deployment mode')
    worker_state = {'enabled': run_worker, 'last_cycle': None, 'last_error': None}
    started = time.monotonic()
    key_header = APIKeyHeader(name='X-API-Key', auto_error=False)

    def require_key(provided: str | None = Security(key_header)):
        if configured_key and (provided is None or not secrets.compare_digest(provided.encode('utf-8'), configured_key.encode('utf-8'))):
            raise HTTPException(401, 'Valid X-API-Key required')

    store=Store(db_path or os.getenv('FLOWSYNC_DB','data/flowsync.db'))
    async def worker():
        while True:
            try:
                processed=await asyncio.to_thread(store.process_one)
                worker_state.update(last_cycle=time.time(), last_error=None)
                if not processed: await asyncio.sleep(.2)
            except Exception:
                worker_state['last_error'] = 'Queue processing error'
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

    app=FastAPI(title='FlowSync',version='3.0.0',lifespan=lifespan)
    app.state.store=store
    app.mount('/static',StaticFiles(directory=STATIC),name='static')

    @app.get('/',include_in_schema=False)
    @app.get('/transactions',include_in_schema=False)
    @app.get('/analytics',include_in_schema=False)
    @app.get('/system',include_in_schema=False)
    @app.get('/submit',include_in_schema=False)
    def home(): return FileResponse(STATIC/'index.html', headers={'Cache-Control':'no-store'})

    @app.get('/health')
    def health():
        store.stats()
        return {'status':'healthy','database':'reachable'}

    router = APIRouter(dependencies=[Depends(require_key)])

    @router.post('/api/events',status_code=202)
    def submit(event:Event):
        result,created=store.submit(event.source,event.external_id,event.payload.model_dump(),event.mode)
        return JSONResponse({'id':result['id'],'status':result['status'],'duplicate':not created},status_code=202 if created else 200)

    @router.post('/api/events/bulk',status_code=202)
    def bulk(batch:BulkEvents):
        results=store.submit_bulk([e.model_dump() for e in batch.events])
        items=[{'id':r['id'],'status':r['status'],'duplicate':not created} for r,created in results]
        return {'received':len(items),'accepted':sum(not x['duplicate'] for x in items),
                'duplicates':sum(x['duplicate'] for x in items),'items':items}

    @router.get('/api/events')
    def events(status:Status|None=None,source:Source|None=None,limit:int=Query(100,ge=1,le=500),
               search:str|None=Query(None,max_length=100),offset:int=Query(0,ge=0)):
        return store.list_events(status,source,limit,search,offset)

    @router.get('/api/events/export.csv')
    def export(status:Status|None=None,source:Source|None=None,search:str|None=Query(None,max_length=100),
               limit:int=Query(5000,ge=1,le=5000),offset:int=Query(0,ge=0)):
        rows=store.list_events(status,source,limit+1,search,offset)
        fields=['id','external_id','source','status','attempts','created_at','completed_at','error']
        output=io.StringIO(newline='')
        writer=csv.writer(output)
        writer.writerow(fields)
        for row in rows[:limit]:
            writer.writerow([csv_safe(row[field]) for field in fields])
        return Response(output.getvalue(),media_type='text/csv',headers={
            'Content-Disposition':'attachment; filename="flowsync-events.csv"',
            'X-Export-Count':str(min(len(rows),limit)),
            'X-Export-Truncated':str(len(rows)>limit).lower(), 'Cache-Control':'no-store'})

    @router.get('/api/events/{eid}')
    def detail(eid:str):
        result=store.detail(eid)
        if result is None: raise HTTPException(404,'Event not found')
        return result

    @router.post('/api/events/{eid}/replay',status_code=202)
    def replay(eid:str):
        result=store.replay(eid)
        if result=='missing': raise HTTPException(404,'Event not found')
        if result=='conflict': raise HTTPException(409,'Only failed events can be replayed')
        return {'id':eid,'status':'queued'}

    @router.get('/api/stats')
    def stats(): return store.stats()

    @router.get('/api/analytics')
    def analytics(window:Literal['24h','7d','30d']='24h'):
        return store.analytics(window)

    @router.get('/api/system')
    def system():
        store.stats()
        last = worker_state['last_cycle']
        state = 'disabled' if not run_worker else 'degraded' if worker_state['last_error'] or (last and time.time()-last>10) else 'running' if last else 'starting'
        return {'database':'reachable','worker':state,'last_cycle':last,'uptime_seconds':int(time.monotonic()-started),'key_required':bool(configured_key),'version':app.version,'sources':'simulated'}

    @router.post('/api/demo',status_code=202)
    def demo():
        batch=uuid.uuid4().hex[:8]
        for i in range(12):
            store.submit(['orders','payments','inventory'][i%3],f'DEMO-{batch}-{i+1:02}',{'customer':f'Customer {i+1}','amount_cents':(i+1)*1250,'currency':'usd'},'permanent' if i==10 else 'transient' if i in (3,7) else 'normal')
        return {'accepted':12,'expected_failures':1,'expected_retries':2}
    app.include_router(router)
    return app

app=create_app()
