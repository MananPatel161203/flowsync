"""Exercise the real API and worker using an isolated temporary SQLite database."""
import csv
import io
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app.main import create_app


def wait_for(client, predicate, timeout=12):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        stats = client.get('/api/stats').json()
        if predicate(stats):
            return stats
        time.sleep(0.15)
    raise AssertionError(f'Worker did not reach expected state: {stats}')


def main():
    with tempfile.TemporaryDirectory() as tmp:
        app = create_app(Path(tmp) / 'smoke.db', api_key='disposable-smoke-key')
        with TestClient(app) as c:
            assert c.get('/health').status_code == 200
            assert c.get('/api/stats').status_code == 401
            assert c.get('/api/analytics', headers={'X-API-Key':'wrong'}).status_code == 401
            c.headers.update({'X-API-Key':'disposable-smoke-key'})
            print('PASS: health and API protection')
            assert all(c.get(route).status_code == 200 for route in ('/', '/transactions', '/analytics', '/submit', '/system', '/static/app.js'))
            print('PASS: five page routes and frontend asset')
            assert c.post('/api/demo').status_code == 202
            wait_for(c, lambda s: s['success'] == 11 and s['failed'] == 1)
            failed = c.get('/api/events?status=failed').json()
            assert len(failed) == 1
            eid = failed[0]['id']
            record = c.get(f'/api/events/{eid}').json()
            assert record['attempts'] == 3 and record['delivery'] is None
            assert c.post(f'/api/events/{eid}/replay').status_code == 202
            wait_for(c, lambda s: s['success'] == 12 and s['failed'] == 0)
            print('PASS: 12-event batch, retries, failure and replay')
            events = [{'source':'orders','external_id':f'SMOKE-{i}', 'payload':{'customer':'Demo','currency':'gbp','amount_cents':100}} for i in range(3)]
            body = {'events':events}
            assert c.post('/api/events/bulk',json=body).json()['accepted'] == 3
            assert c.post('/api/events/bulk',json=body).json()['duplicates'] == 3
            assert c.post('/api/events',json=events[0]).status_code == 200
            assert c.post('/api/events',json={**events[0],'payload':{**events[0]['payload'],'amount_cents':-1}}).status_code == 422
            wait_for(c, lambda s: s['success'] == 15)
            print('PASS: bulk submission, validation and deduplication')
            results = c.get('/api/events?search=SMOKE-&limit=2').json()
            assert len(results) == 2
            more = c.get('/api/events?search=SMOKE-&limit=2&offset=2').json()
            assert len(more) == 1 and more[0]['id'] not in [x['id'] for x in results]
            assert c.get(f"/api/events/{results[0]['id']}").json()['delivery']['currency']=='GBP'
            data = c.get('/api/events/export.csv?search=SMOKE-')
            assert len(list(csv.DictReader(io.StringIO(data.text)))) == 3
            assert data.headers['X-Export-Count'] == '3'
            print('PASS: search, pagination, normalization and CSV')
            a = c.get('/api/analytics?window=7d').json()
            assert len(a['buckets']) == 7 and sum(b['total'] for b in a['buckets'])==15
            assert sum(b['success'] for b in a['buckets'])==15
            s = c.get('/api/system').json()
            assert s['key_required'] and s['worker']=='running'
            print('PASS: real analytics and worker health')
    print('API smoke check passed (6 groups). Database was temporary.')


if __name__ == '__main__':
    main()
