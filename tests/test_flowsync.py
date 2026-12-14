import time
from fastapi.testclient import TestClient
from app.main import create_app
from app.store import Store
import pytest

@pytest.fixture
def store(tmp_path):
    s=Store(tmp_path/'test.db'); s.init(); return s

PAYLOAD={'customer':'  Alex  ','amount_cents':1250,'currency':'usd'}

def test_normal_delivery(store):
    e,new=store.submit('orders','A1',PAYLOAD)
    assert new and store.process_one()
    d=store.detail(e['id'])
    assert d['status']=='success' and d['attempts']==1
    assert d['delivery']=={'reference':'A1','system':'orders','customer':'Alex','amount_cents':1250,'currency':'USD'}

def test_duplicate(store):
    a,_=store.submit('orders','A1',PAYLOAD)
    b,new=store.submit('orders','A1',PAYLOAD)
    assert not new and a['id']==b['id'] and store.stats()['total']==1
    assert store.submit('payments','A1',PAYLOAD)[1]

def test_transient_retry(store):
    e,_=store.submit('orders','A2',PAYLOAD,'transient')
    t=time.time()+1
    assert store.process_one(t)
    assert store.detail(e['id'])['status']=='retrying'
    assert not store.process_one(t+.5)
    assert store.process_one(t+1)
    assert store.detail(e['id'])['attempts']==2
    assert store.detail(e['id'])['status']=='success'

def test_permanent_failure_and_replay(store):
    e,_=store.submit('inventory','A3',PAYLOAD,'permanent')
    t=time.time()+1
    for offset in (0,1,3): assert store.process_one(t+offset)
    d=store.detail(e['id'])
    assert d['status']=='failed' and d['attempts']==3 and d['delivery'] is None
    assert store.replay(e['id'])=='ok'
    assert store.process_one(t+4)
    d=store.detail(e['id'])
    assert d['status']=='success' and len(d['history'])==6
    assert store.replay(e['id'])=='conflict'

def test_persistence(store):
    e,_=store.submit('orders','A4',PAYLOAD)
    restarted=Store(store.path); restarted.init()
    assert restarted.process_one()
    assert restarted.detail(e['id'])['status']=='success'

def test_api(tmp_path):
    app=create_app(tmp_path/'api.db',run_worker=False,api_key='')
    with TestClient(app) as c:
        assert c.get('/').status_code==200
        assert c.get('/static/app.js').status_code==200
        assert c.get('/health').json()['status']=='healthy'
        body={'source':'orders','external_id':'X1','payload':PAYLOAD}
        r=c.post('/api/events',json=body); assert r.status_code==202
        eid=r.json()['id']
        assert c.post('/api/events',json=body).json()['duplicate']
        assert c.post('/api/events',json={**body,'source':'unknown'}).status_code==422
        assert c.post('/api/events',json={**body,'payload':{**PAYLOAD,'amount_cents':-1}}).status_code==422
        assert c.get('/api/events?source=orders&status=queued').json()[0]['id']==eid
        assert c.get('/api/events?source=payments').json()==[]
        assert c.get('/api/events/missing').status_code==404
        assert c.post('/api/events/'+eid+'/replay').status_code==409
        assert c.post('/api/events/missing/replay').status_code==404
        assert c.post('/api/demo').json()['accepted']==12
        assert c.get('/api/stats').json()['total']==13

def test_live_worker(tmp_path):
    with TestClient(create_app(tmp_path/'live.db',api_key='')) as c:
        c.post('/api/demo')
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            s=c.get('/api/stats').json()
            if s['success']==11 and s['failed']==1: break
            time.sleep(.1)
        assert s['total']==12 and s['success']==11 and s['failed']==1
        eid=c.get('/api/events?status=failed').json()[0]['id']
        assert c.post('/api/events/'+eid+'/replay').status_code==202
        deadline=time.monotonic()+3
        while time.monotonic()<deadline:
            s=c.get('/api/stats').json()
            if s['success']==12: break
            time.sleep(.1)
        assert s['success']==12 and s['failed']==0


def test_gbp_currency(tmp_path):
    app = create_app(tmp_path / 'gbp.db', run_worker=False,api_key='')
    with TestClient(app) as client:
        response = client.post('/api/events', json={
            'source': 'payments',
            'external_id': 'GBP-001',
            'payload': {'customer': 'Test Customer', 'amount_cents': 5000, 'currency': 'gbp'},
        })
        assert response.status_code == 202
        event_id = response.json()['id']
        assert app.state.store.process_one()
        event = client.get(f'/api/events/{event_id}').json()
        assert event['delivery']['currency'] == 'GBP'
