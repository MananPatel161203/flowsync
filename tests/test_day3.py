import time
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.store import Store

@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path/'day3.db', run_worker=False, api_key='')) as c:
        yield c

def test_navigation_routes(client):
    for path in ['/', '/transactions', '/analytics', '/submit', '/system']:
        r=client.get(path)
        assert r.status_code==200 and 'text/html' in r.headers['content-type']
        assert 'id="eventform"' in r.text and 'id="theme"' in r.text
    assert client.get('/unknown').status_code==404
    assert client.get('/static/app.js').status_code==200

@pytest.mark.parametrize('window,count,step',[('24h',24,3600),('7d',7,86400),('30d',30,86400)])
def test_analytics_empty(client,window,count,step):
    r=client.get('/api/analytics',params={'window':window}).json()
    assert r['timezone']=='UTC' and r['bucket_seconds']==step
    assert len(r['buckets'])==count
    assert all(b['total']==0 and b['average_latency_ms'] is None for b in r['buckets'])
    assert all(b['start']%step==0 for b in r['buckets'])

def test_analytics_real_outcomes(client):
    store=client.app.state.store
    payload={'customer':'Demo','amount_cents':100,'currency':'USD'}
    store.submit('orders','A',payload)
    store.submit('payments','B',payload,'permanent')
    store.submit('inventory','C',payload,'transient')
    now=time.time()+.01
    for _ in range(3): store.process_one(now=now)
    store.process_one(now=now+1.1)
    store.process_one(now=now+1.1)
    store.process_one(now=now+3.2)
    store.submit('orders','D',payload)
    buckets=client.get('/api/analytics').json()['buckets']
    assert sum(b['total'] for b in buckets)==4
    assert sum(b['success'] for b in buckets)==2
    assert sum(b['failed'] for b in buckets)==1
    assert sum(b['pending'] for b in buckets)==1
    assert any(b['average_latency_ms'] is not None for b in buckets)
    assert client.get('/api/analytics?window=bad').status_code==422

def test_analytics_window_excludes_old_events(tmp_path):
    s=Store(tmp_path/'old.db');s.init()
    s.submit('orders','OLD',{'customer':'Demo','amount_cents':0,'currency':'USD'})
    assert sum(b['total'] for b in s.analytics('24h',now=time.time()+172800)['buckets'])==0
    assert sum(b['total'] for b in s.analytics('7d',now=time.time()+172800)['buckets'])==1

def test_system_status(client):
    r=client.get('/api/system').json()
    assert r['database']=='reachable' and r['worker']=='disabled'
    assert r['version']=='3.0.0' and not r['key_required'] and r['sources']=='simulated'

def test_new_endpoints_protected(tmp_path):
    with TestClient(create_app(tmp_path/'secure.db',run_worker=False,api_key='test')) as c:
        for path in ['/api/analytics','/api/system']:
            assert c.get(path).status_code==401
            assert c.get(path,headers={'X-API-Key':'test'}).status_code==200
        assert c.get('/api/system',headers={'X-API-Key':'test'}).json()['key_required']

def test_cloud_fails_closed(tmp_path,monkeypatch):
    monkeypatch.setenv('FLOWSYNC_REQUIRE_KEY','true')
    with pytest.raises(RuntimeError,match='required'):
        create_app(tmp_path/'bad.db',api_key='')
    with TestClient(create_app(tmp_path/'good.db',run_worker=False,api_key='test')) as c:
        assert c.get('/api/stats').status_code==401
        assert c.get('/health').status_code==200
