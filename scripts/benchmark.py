"""Local storage and processing benchmark; no HTTP or network latency included."""
import argparse
import sys
import tempfile
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.store import Store

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--events',type=int,default=500)
args=parser.parse_args()
if args.events<1: parser.error('--events must be positive')
with tempfile.TemporaryDirectory() as tmp:
    store=Store(Path(tmp)/'benchmark.db');store.init()
    t=time.perf_counter()
    for i in range(args.events):
        store.submit('orders',f'BENCH-{i}',{'customer':'Benchmark','amount_cents':100,'currency':'usd'})
    submitted=time.perf_counter()-t
    t=time.perf_counter()
    while store.process_one(): pass
    processed=time.perf_counter()-t
    stats=store.stats()
    assert stats['success']==args.events
    print(f'Events: {args.events}; delivered: {stats["success"]}')
    print(f'Enqueue: {submitted:.3f}s; processing: {processed:.3f}s')
    print(f'Local processing rate: {args.events/processed:.1f} events/s')
    print('Scope: direct Store calls, single process, local SQLite, normal events only.')
