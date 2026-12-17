"""Bounded local execution. Results belong to the submitting session only."""

from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore

from nyame_metrics import measure
from review import run_review

_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="review")
_slots = BoundedSemaphore(4)


def submit(data, mode, remote=False):
    if not _slots.acquire(blocking=False):
        return None
    try:
        engine = run_review
        if remote:
            from remote_review import dispatch

            engine = dispatch
        job = _pool.submit(measure, engine, {n: d.copy() for n, d in data.items()}, mode)
    except Exception:
        _slots.release()
        raise
    job.add_done_callback(lambda _: _slots.release())
    return job
