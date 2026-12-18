# Performance benchmark

## Method

The included script inserts normal synthetic order events into a fresh temporary SQLite database, then drains the queue with direct Store calls in one process. Enqueue and processing are timed separately. Every event must reach success. No existing app data is changed.

Run from the repository root:

```powershell
.\.venv\Scripts\python.exe scripts/benchmark.py --events 500
.\.venv\Scripts\python.exe scripts/benchmark.py --events 1000
```

## Observed Day 4 reference runs

Environment: Linux x86_64, Python 3.12.16, SQLite 3.55.0; development environment, not the user's Windows laptop. One run per workload.

| Submitted | Delivered | Enqueue time | Processing time | Processing throughput |
|---:|---:|---:|---:|---:|
| 500 | 500 | 0.140 s | 0.184 s | 2,721.6 events/s |
| 1,000 | 1,000 | 0.340 s | 0.486 s | 2,056.2 events/s |

Throughput is reported by the benchmark script using unrounded processing durations. Both runs processed 100% of the normal synthetic input. These measurements exclude HTTP, client latency, worker polling, simulated retries and network costs; they are not a production load test and do not establish system capacity or a guaranteed throughput.

For a resume, reproduce measurements on your own machine. Record hardware, OS, Python version and measured values; repeat workloads several times and report the median if you want a more robust result. Do not mix these development-environment rates with your own machine's results.
