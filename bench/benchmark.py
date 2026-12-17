"""
How Nyame holds up as the data grows: 10,000, 100,000 and 1,000,000 work-order records.

Each size runs in a fresh process (so memory numbers don't carry over) and times every stage a visitor's
data goes through:

  generate   make N synthetic work orders, equipment written 7 different ways (not timed as Nyame's work)
  read       parse the CSV and type every column (intake.read_any)
  pipeline   filter to corrective work, then group and count by equipment (pipeline.apply_pipeline)
  fuzzy      match every equipment reference to one canonical tag (fuzzy.match_references)
  analyze    the full maintenance analysis: MTBF, MTTR, repeats, trends, risk (maintenance.analyze)
  web        build the connected web (capped at web.MAX_RECORDS records, as in the app)
  store      write to the database and read back (SQLite here; PostgreSQL when DATABASE_URL is set)

Run:  python3 bench/benchmark.py            (all sizes)
      python3 bench/benchmark.py 10000      (one size)
Writes docs/benchmarks.md and docs/benchmarks.json.
"""
import json
import os
import platform
import resource
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
SIZES = [10_000, 100_000, 1_000_000]
TMP = os.path.join(ROOT, "bench", "tmp")


def peak_mb():
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024 * 1024) if sys.platform == "darwin" else peak / 1024   # bytes on macOS, KB on Linux


def make_frame(n, seed=7):
    import numpy as np
    import pandas as pd
    rng = np.random.default_rng(seed)
    codes = ["P", "C", "M", "F", "V", "CV", "E", "G"]
    words = {"P": "Pump", "C": "Compressor", "M": "Motor", "F": "Fan", "V": "Valve", "CV": "Conveyor", "E": "HX", "G": "Generator"}
    assets = [(c, num, u) for c in codes for num in range(1, 61) for u in ("", "A", "B")][:1200]
    pick = rng.integers(0, len(assets), n)
    style = rng.integers(0, 7, n)
    def spell(i, s):
        c, num, u = assets[i]
        return [f"{c}-{num}{u}", f"{words[c]} {num}{u}", f"{c}{num:04d}{u}", f"{words[c].lower()} no. {num} {u}".strip(),
                f"{c}{num}{u}", f"{c}-{num:03d}-{u}".rstrip("-"), f"{c}{num}{u}_ALM"][s]
    combos = {}
    equipment = [combos.setdefault((i, s), spell(i, s)) for i, s in zip(pick.tolist(), style.tolist())]
    start = np.datetime64("2023-01-01T00:00")
    raised = start + rng.integers(0, 3 * 365 * 24 * 60, n).astype("timedelta64[m]")
    hours = rng.gamma(2.0, 2.5, n)
    kinds = rng.choice(["Corrective", "Preventive", "Inspection"], n, p=[0.35, 0.5, 0.15])
    modes = rng.choice(["bearing failure", "seal leak", "overheating", "trip", "belt failure", "valve failure"], n)
    return pd.DataFrame({
        "WO Number": [f"WO-{i:07d}" for i in range(n)],
        "Date Raised": pd.to_datetime(raised).strftime("%d/%m/%Y %H:%M"),
        "Completed": pd.to_datetime(raised + (hours * 60).astype("timedelta64[m]")).strftime("%d/%m/%Y %H:%M"),
        "Equipment": equipment, "Work Type": kinds,
        "Failure Mode": np.where(kinds == "Corrective", modes, ""),
        "Description": np.where(kinds == "Corrective", "Unit " + modes + ", repaired.", "Routine PM, OK."),
        "Downtime (h)": np.where(kinds == "Corrective", hours.round(1), 0),
        "Cost (GBP)": (rng.gamma(2.0, 300, n)).round(2)})


def run_one(n):
    from intake import read_any
    from pipeline import apply_pipeline
    from fuzzy import match_references
    from maintenance import analyze
    from web import build_web
    import storage

    os.makedirs(TMP, exist_ok=True)
    stages = {}
    t = time.perf_counter()
    frame = make_frame(n)
    path = os.path.join(TMP, f"work_orders_{n}.csv")
    frame.to_csv(path, index=False)
    stages["generate"] = time.perf_counter() - t
    raw = open(path, "rb").read()

    def timed(name, fn):
        t0 = time.perf_counter()
        out = fn()
        stages[name] = time.perf_counter() - t0
        return out

    result = timed("read", lambda: read_any("work_orders.csv", raw))[0]
    typed = result["frame"]
    datasets = {"work_orders": {**result, "parent": None, "steps": []}}
    steps = [{"op": "filter", "column": "Work Type", "operator": "equals", "value": "Corrective"},
             {"op": "group", "by": ["Equipment"], "aggregations": [{"column": "Equipment", "func": "count"}]}]
    out, _, error = timed("pipeline", lambda: apply_pipeline(typed, steps, {}))
    assert error is None, error
    mapping, _ = timed("fuzzy", lambda: match_references(typed["Equipment"]))
    report = timed("analyze", lambda: analyze(datasets))
    web = timed("web", lambda: build_web(datasets))
    url = os.environ.get("DATABASE_URL") or f"sqlite:///{os.path.join(TMP, f'bench_{n}.db')}"
    if url.startswith("sqlite") and os.path.exists(url[10:]):
        os.remove(url[10:])
    wid = timed("store", lambda: storage.save_workspace(f"bench {n}", datasets, url))
    back = timed("load", lambda: storage.load_workspace(wid, url))
    storage.delete_workspace(wid, url)
    total = sum(v for k, v in stages.items() if k != "generate")
    return {"records": n, "seconds": {k: round(v, 3) for k, v in stages.items()}, "total_seconds": round(total, 2),
            "records_per_second": int(n / total), "peak_memory_mb": round(peak_mb()),
            "checks": {"rows read": len(typed), "columns typed as dates": int(sum(str(t).startswith("datetime") for t in typed.dtypes)),
                       "distinct spellings": len(mapping), "canonical assets": len(set(mapping.values())),
                       "assets analysed": len(report["assets"]), "repeat failures found": len(report["repeats"]),
                       "web points": len(web.nodes), "rows back from database": len(back["work_orders"]["frame"])},
            "database": "PostgreSQL" if url.startswith("postgres") else "SQLite"}


def write_report(results):
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    meta = {"machine": f"{platform.machine()} · {platform.system()} {platform.release()}",
            "python": platform.python_version(), "cpu_count": os.cpu_count()}
    json.dump({"meta": meta, "results": results}, open(os.path.join(ROOT, "docs", "benchmarks.json"), "w"), indent=2)
    stages = ["read", "pipeline", "fuzzy", "analyze", "web", "store", "load"]
    lines = ["# Benchmarks", "", f"Machine: {meta['machine']}, Python {meta['python']}, {meta['cpu_count']} CPUs. "
             "Synthetic work orders with equipment written 7 ways; made by `bench/benchmark.py`.", "",
             "| records | " + " | ".join(stages) + " | total | records/s | peak memory |",
             "|---:|" + "---:|" * (len(stages) + 3)]
    for r in results:
        lines.append(f"| {r['records']:,} | " + " | ".join(f"{r['seconds'][s]:.2f}s" for s in stages)
                     + f" | {r['total_seconds']:.1f}s | {r['records_per_second']:,} | {r['peak_memory_mb']:,} MB |")
    lines += ["", "Checks (the work was really done, not skipped):", ""]
    for r in results:
        lines.append(f"- **{r['records']:,}**: " + ", ".join(f"{k} {v:,}" for k, v in r["checks"].items())
                     + f"; database {r['database']}")
    lines += ["", "The web is capped at `web.MAX_RECORDS` records by design (a picture of a million dots helps no one), "
              "so its time stays flat; every other stage processes every record."]
    open(os.path.join(ROOT, "docs", "benchmarks.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--one":
        print(json.dumps(run_one(int(sys.argv[2]))))
        sys.exit(0)
    sizes = [int(a) for a in sys.argv[1:]] or SIZES
    results = []
    for n in sizes:
        print(f"running {n:,} records…", file=sys.stderr, flush=True)
        # lift the hosted app's per-table row cap, so every record is really read
        env = {**os.environ, "NYAME_MAX_ROWS": str(max(n, 200_000))}
        done = subprocess.run([sys.executable, __file__, "--one", str(n)], capture_output=True, text=True, env=env)
        if done.returncode:
            sys.exit(done.stderr)
        results.append(json.loads(done.stdout.strip().splitlines()[-1]))
    write_report(results)
