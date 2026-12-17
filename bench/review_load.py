"""Exercise the same bounded queue the web app uses. Synthetic inputs only."""

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from review_jobs import submit


def request(i):
    data = {
        str(i): dict(
            source="mock",
            kind="table",
            frame=pd.DataFrame(
                dict(order_id=np.arange(50000), quantity=2, price=3, total=6, stock=np.arange(50000) % 20)
            ),
        )
    }
    start = time.perf_counter()
    job = submit(data, "Commercial")
    if job is None:
        raise RuntimeError("Queue full")
    result = job.result(timeout=60)
    assert len(result["flags"]) == 1
    flag = result["flags"][0]
    assert flag["dataset"] == str(i) and flag["count"] == 2500
    return time.perf_counter() - start


if __name__ == "__main__":
    start = time.perf_counter()
    with ThreadPoolExecutor(4) as clients:
        times = list(clients.map(request, range(40)))
    print(
        f"40 runs, 4 clients, 2 workers, 50k rows/run. Total {time.perf_counter() - start:.3f}s. Median {np.median(times):.3f}s. p95 {np.percentile(times, 95):.3f}s."
    )
