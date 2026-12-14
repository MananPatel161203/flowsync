import csv
import io
import pytest
from fastapi.testclient import TestClient
from app.main import create_app


def event(ref='TEST-1', source='orders', **overrides):
    return {'source':source,'external_id':ref,'payload':{'customer':'Demo','amount_cents':100,'currency':'usd'},**overrides}


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path/'day2.db',run_worker=False,api_key='')) as c:
        yield c


def test_key_protects_all_api_routes(tmp_path):
    with TestClient(create_app(tmp_path/'secure.db',run_worker=False,api_key='local-test-key')) as c:
        assert c.get('/health').status_code==200
        assert c.get('/').status_code==200
        for method,path,body in [('GET','/api/stats',None),('GET','/api/events',None),('GET','/api/events/export.csv',None),('GET','/api/events/missing',None),('POST','/api/events',event()),('POST','/api/events/bulk',{'events':[event()]}),('POST','/api/demo',None),('POST','/api/events/missing/replay',None)]:
            kwargs={'json':body} if body is not None else {}
            assert c.request(method,path,**kwargs).status_code==401
            assert c.request(method,path,headers={'X-API-Key':'wrong'},**kwargs).status_code==401
        key={'X-API-Key':'local-test-key'}
        assert c.post('/api/events',json=event(),headers=key).status_code==202
        assert c.get('/api/stats',headers=key).json()['total']==1
        assert c.get('/api/events/export.csv',headers=key).status_code==200
        assert c.post('/api/events/bulk',json={'events':[event('B')]},headers=key).status_code==202


def test_environment_key(tmp_path,monkeypatch):
    monkeypatch.setenv('FLOWSYNC_API_KEY','from-env')
    with TestClient(create_app(tmp_path/'env.db',run_worker=False)) as c:
        assert c.get('/api/stats').status_code==401
        assert c.get('/api/stats',headers={'X-API-Key':'from-env'}).status_code==200


def test_bulk_duplicates_and_sources(client):
    client.post('/api/events',json=event('A'))
    r=client.post('/api/events/bulk',json={'events':[event('A'),event('B'),event('B'),event('A','payments')]})
    assert r.status_code==202
    d=r.json(); assert (d['received'],d['accepted'],d['duplicates'])==(4,2,2)
    assert d['items'][1]['id']==d['items'][2]['id']
    assert client.get('/api/stats').json()['total']==3


def test_bulk_validation_is_atomic(client):
    bad=event('BAD');bad['payload']['amount_cents']=-1
    for batch in [[],[event('OK'),bad],[event(str(i)) for i in range(101)]]:
        assert client.post('/api/events/bulk',json={'events':batch}).status_code==422
    assert client.get('/api/stats').json()['total']==0


def test_search_and_pagination(client):
    for ref,source in [('DAY2-100','orders'),('day2-200','payments'),('DAY2-300','orders'),('OTHER','orders')]:
        client.post('/api/events',json=event(ref,source))
    assert len(client.get('/api/events',params={'search':'day2','source':'orders','status':'queued'}).json())==2
    all_rows=client.get('/api/events',params={'search':'DAY2'}).json()
    assert len(all_rows)==3
    assert client.get('/api/events',params={'search':'DAY2','limit':1,'offset':1}).json()[0]['id']==all_rows[1]['id']
    assert client.get('/api/events',params={'search':all_rows[0]['id']}).json()[0]['id']==all_rows[0]['id']
    assert client.get('/api/events',params={'offset':-1}).status_code==422


def test_search_literal_and_sql_safe(client):
    for ref in ['A%_1','ABC1','A!1']:
        client.post('/api/events',json=event(ref))
    for pattern,expected in [('%_','A%_1'),('!','A!1')]:
        assert [r['external_id'] for r in client.get('/api/events',params={'search':pattern}).json()]==[expected]
    assert client.get('/api/events',params={'search':"' OR 1=1 --"}).json()==[]


def test_csv_filters_and_formula_safety(client):
    client.post('/api/events',json=event('=1+1'))
    client.post('/api/events',json=event('P1','payments'))
    r=client.get('/api/events/export.csv',params={'source':'orders','status':'queued','search':'=1'})
    assert r.status_code==200 and r.headers['content-type'].startswith('text/csv')
    assert 'attachment' in r.headers['content-disposition']
    rows=list(csv.DictReader(io.StringIO(r.text)))
    assert len(rows)==1 and rows[0]['external_id']=="'=1+1"
    assert 'payload' not in rows[0]
    assert r.headers['X-Export-Count']=='1' and r.headers['X-Export-Truncated']=='false'


def test_csv_limits(client):
    for ref in ['A','B','C']: client.post('/api/events',json=event(ref))
    r=client.get('/api/events/export.csv',params={'limit':2})
    assert r.headers['X-Export-Count']=='2' and r.headers['X-Export-Truncated']=='true'
    r=client.get('/api/events/export.csv',params={'limit':2,'offset':2})
    assert r.headers['X-Export-Count']=='1' and r.headers['X-Export-Truncated']=='false'
    assert client.get('/api/events/export.csv',params={'limit':5001}).status_code==422


def test_bulk_transaction_rolls_back(tmp_path):
    from app.store import Store
    store=Store(tmp_path/'rollback.db');store.init()
    with pytest.raises(TypeError):
        store.submit_bulk([event('OK'),{'source':'orders'}])
    assert store.stats()['total']==0
