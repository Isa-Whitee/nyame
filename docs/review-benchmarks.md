# Commercial review benchmark

Darwin arm64 · Python 3.15.3. Three checks of each seven-column synthetic table in a fresh process per size. Times cover the review engine only. Peak process memory includes the generated table. Excludes upload, parsing, worker scheduling, network and rendering. Assertions verify every planted price mismatch, payment failure and stock threshold count.

| Rows | Median | Slowest | Rows/s (median) | Peak MiB |
| ---: | ---: | ---: | ---: | ---: |
| 10,000 | 0.005s | 0.007s | 2,198,648 | 106.0 |
| 100,000 | 0.019s | 0.021s | 5,193,265 | 138.1 |
| 500,000 | 0.096s | 0.100s | 5,214,734 | 291.5 |
| 1,000,000 | 0.181s | 0.195s | 5,534,679 | 416.2 |
