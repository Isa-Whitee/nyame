# Benchmarks

Machine: arm64 · Darwin 24.6.0, Python 3.15.3, 8 CPUs. Synthetic work orders with equipment written 7 ways; made by `bench/benchmark.py`.

| records | read | pipeline | fuzzy | analyze | web | store | load | total | records/s | peak memory |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 10,000 | 0.16s | 0.00s | 0.01s | 0.85s | 2.75s | 0.10s | 0.03s | 3.9s | 2,567 | 181 MB |
| 100,000 | 1.41s | 0.01s | 0.06s | 1.06s | 4.28s | 0.81s | 0.29s | 7.9s | 12,623 | 328 MB |
| 1,000,000 | 14.97s | 0.08s | 0.52s | 4.93s | 4.20s | 7.24s | 3.26s | 35.2s | 28,414 | 1,113 MB |

Checks (the work was really done, not skipped):

- **10,000**: rows read 10,000, columns typed as dates 2, distinct spellings 5,837, canonical assets 1,200, assets analysed 1,200, repeat failures found 52, web points 6,520, rows back from database 10,000; database SQLite
- **100,000**: rows read 100,000, columns typed as dates 2, distinct spellings 8,400, canonical assets 1,200, assets analysed 1,200, repeat failures found 4,525, web points 6,502, rows back from database 100,000; database SQLite
- **1,000,000**: rows read 1,000,000, columns typed as dates 2, distinct spellings 8,400, canonical assets 1,200, assets analysed 1,200, repeat failures found 258,679, web points 6,543, rows back from database 1,000,000; database SQLite

The web is capped at `web.MAX_RECORDS` records by design (a picture of a million dots helps no one), so its time stays flat; every other stage processes every record.
