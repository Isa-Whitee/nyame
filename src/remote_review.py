"""Opt-in queue for a trusted, private Docker network. JSON + Arrow only."""

import base64
import os

import pyarrow as pa
from celery import Celery

from review import run_review

url = os.environ.get("NYAME_REDIS", "redis://queue:6379/0")
app = Celery("nyame", broker=url, backend=url)
app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    result_expires=300,
    task_ignore_result=False,
    worker_prefetch_multiplier=1,
    task_publish_retry=False,
    broker_connection_max_retries=1,
    task_time_limit=160,
    task_remote_tracebacks=False,
)


def pack(data):
    message = {}
    total = 0
    for name, d in data.items():
        if d["kind"] == "entities":
            continue
        table = pa.Table.from_pandas(d["frame"], preserve_index=False)
        stream = pa.BufferOutputStream()
        with pa.ipc.new_stream(stream, table.schema) as writer:
            writer.write_table(table)
        buf = stream.getvalue()
        total += len(buf)
        if total > 32 * 1024**2:
            raise ValueError("Use local processing for batches larger than 32 MiB.")
        message[name] = {k: d.get(k) for k in ("kind", "source", "parent", "note")}
        message[name]["arrow"] = base64.b64encode(buf).decode()
    return message


@app.task(name="nyame.review")
def compute(payload, mode):
    if mode == "Case review":
        raise ValueError("Case review stays on the application server.")
    data = {}
    for name, metadata in payload.items():
        d = metadata.copy()
        d["frame"] = pa.ipc.open_stream(base64.b64decode(d.pop("arrow"))).read_pandas()
        data[name] = d
    return run_review(data, mode)


def dispatch(data, mode):
    if mode == "Case review":
        raise ValueError("Case review stays on the application server.")
    task = compute.apply_async(args=[pack(data), mode], expires=180, argsrepr="[private records]")
    try:
        return task.get(timeout=180)
    finally:
        task.forget()
