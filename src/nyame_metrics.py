"""Only aggregate operational measurements. Never use file, user or field labels."""

import os

if os.getenv("NYAME_METRICS") == "1":
    from prometheus_client import Counter, Histogram, start_http_server

    records = Counter("nyame_imported_rows", "Rows checked")
    latency = Histogram("nyame_review_seconds", "Wall time including optional worker transport")
    failed = Counter("nyame_failed_runs", "Failed review calls")
    start_http_server(9119)


def measure(fn, data, mode):
    if "latency" not in globals():
        return fn(data, mode)
    with latency.time(), failed.count_exceptions():
        report = fn(data, mode)
        records.inc(sum(x["records"] for x in report["inventory"]))
        return report
