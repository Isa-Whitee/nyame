"""Reproducible, isolated measurements of the new checks. Does not read user data."""

import json
import platform
import resource
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def measure(n):
    import numpy as np
    import pandas as pd

    from review import run_review

    seq = np.arange(n)
    qty = seq % 5 + 1
    table = pd.DataFrame(
        dict(
            order_id=seq,
            quantity=qty,
            unit_price=120,
            subtotal=qty * 120 + (seq % 1000 == 0) * 7,
            stock=seq % 20,
            reorder_point=2,
            status=np.where(seq % 125 == 0, "failed", "paid"),
        )
    )
    data = {"orders": dict(frame=table, kind="table", source="synthetic")}
    durations = []
    for _ in range(3):
        report = run_review(data, "Commercial")
        counts = {x["title"]: x["count"] for x in report["flags"]}
        assert counts["Line amount differs from expected price"] == n // 1000
        assert counts["Failed or disputed transactions"] == n // 125
        assert counts["Stock at or below threshold"] == n * 3 // 20
        assert len(counts) == 3
        durations.append(report["seconds"])
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
        1048576 if sys.platform == "darwin" else 1024
    )
    return [n, statistics.median(durations), max(durations), round(peak, 1)]


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(json.dumps(measure(int(sys.argv[1]))))
    else:
        rows = [
            json.loads(subprocess.check_output([sys.executable, __file__, str(n)]))
            for n in (10000, 100000, 500000, 1000000)
        ]
        lines = [
            "# Commercial review benchmark",
            "",
            f"{platform.system()} {platform.machine()} · Python {platform.python_version()}. "
            "Three checks of each seven-column synthetic table in a fresh process per size. "
            "Times cover the review engine only. Peak process memory includes the generated table. "
            "Excludes upload, parsing, worker scheduling, network and rendering. "
            "Assertions verify every planted price mismatch, payment failure and stock threshold count.",
            "",
            "| Rows | Median | Slowest | Rows/s (median) | Peak MiB |",
            "| ---: | ---: | ---: | ---: | ---: |",
        ]
        for n, median, worst, peak in rows:
            lines.append(f"| {n:,} | {median:.3f}s | {worst:.3f}s | {n / median:,.0f} | {peak} |")
        output = "\n".join(lines) + "\n"
        print(output)
        (ROOT / "docs" / "review-benchmarks.md").write_text(output)
