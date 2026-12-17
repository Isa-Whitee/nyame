# Nyame file review

Start with **PC shop** on Home. This opens two synthetic files. The order at imported row 2 has a recorded subtotal of 285, while 3 × 85 is 255. In **Red flags**, inspect the row, compare the payment, and record whether other charges explain the difference. The tool never edits an order. Open **Review log** to download a readable brief or a structured JSON log.

**Files** shows the source, contents and number of imported records. Click a dataset, page through the records or read a document with its page and line references. Tables are parsed and tidied, so imported positions can differ from physical file lines. Keep originals for verification. Unsupported and empty files are listed for review. No OCR is performed.

## Review modes

Nyame suggests a mode based on file names, column names and short document excerpts. Choose a different mode when appropriate. Use separate sessions for unrelated projects. The scope selector limits checks only. The web, Compare records and Ask Nyame use the full workspace. Changing data, mode, scope or worker resets annotations. Download the review log first. Notes do not persist in database snapshots.

- **Commercial** checks common price, quantity and subtotal columns, stock thresholds, payment status, negative margins and unmatched order, invoice or transaction IDs. Amounts assume comparable units and currencies. A mismatch warrants reconciliation. It does not establish a billing error.
- **Case review** asks questions about imprecise times, missing dates, repeated passages, multiple times under the same event or evidence ID, uncertain wording and gaps between sources. No suspect scoring or automatic identity matching. Review original dates, time zones and context. Timeline dates may be inferred by the graph. Use only data you have permission to process.
- **Maintenance** highlights repeated asset and fault labels, service language and outlying measurements. Open Maintenance for work-order history.
- **Research** checks sample ID coverage, missing observations, numeric extremes and mentions of limitations. **General** covers common data quality issues. Statistical checks use 1.5 times the interquartile range, at least 10 finite measurements and a nonzero interquartile range. Column detection is heuristic.
- Cross-file comparisons require exactly two original tables with the same recognized ID field. Values are compared as trimmed, case-sensitive text after import. Multiple rows may describe one transaction. Keyword checks can catch a negated or already resolved statement. No flags does not certify a file.

## Compare records

- Search uses an inverted index over the first 20,000 records, at most 24 fields of 512 characters each and 2,048 characters per record. For wider coverage use Charts & search.
- Similar labels suggests text pairs via prefix, token and MinHash buckets, then averages Levenshtein and Jaro-Winkler similarities. Union-Find organizes the suggestions. A group can contain indirectly related labels and missed candidates are possible. No merges occur. Test the shop customer field.
- Connection path offers breadth-first shortest paths or Dijkstra with an extra log₂(1 + degree) cost for entering common labels. This preference has no probabilistic meaning. The web samples large datasets. The original eyes, nebula, focused view and interactive strings remain available.
- Replay pipeline resolves saved parent, join and union dependencies in topological order. Missing inputs or cycles stop execution. The replay is a preview and JSON export. Save steps as datasets in Clean up first.
- Charts & search uses DuckDB for full-table grouping, averages, sums and p95, returning the largest 200 groups. The engine runs in memory with external access disabled.

## Testing and performance

Install requirements-dev.txt for the suite and ops/requirements.txt for the optional queue test. Run python3 -m pytest -q, python3 bench/review_benchmark.py and python3 bench/review_load.py. See [benchmark results](review-benchmarks.md). The local queue accepts up to four jobs with two active workers. Tables totaling 25,000 records or more run in the background. In a synthetic run with four concurrent clients and 40 jobs of 50,000 records, median queue-to-result time was 16 ms and p95 was 17 ms. This measures local worker calls only. The public upload cap remains 20 MB per file.

**Pilot** — Start with a non-sensitive table and one agreed task, such as reconciling two exports. Compare results with a manual check of the same files. Record minutes and feedback in Measure a pilot, export the pilot result, and track missed issues and false positives separately. Repeat with consenting users before making adoption or savings claims. No tracking or automatic feedback collection is enabled.

## Optional infrastructure

The normal local launcher needs neither a broker nor a database. Standard Docker Compose adds a shared PostgreSQL database. Only use it with trusted collaborators. New databases get indexes for workspace history and dataset loading. Existing installations need a separate index migration. No existing database is changed by this release.

For an isolated trusted Docker host, set NYAME_GRAFANA_PASSWORD in the environment, then run

    docker build -t nyame-local:base .
    docker compose -f docker-compose.yml -f compose.scale.yml up --build

Open localhost:8501, localhost:3000 for Grafana or localhost:9090 for Prometheus. Dashboard metrics contain row counts, runs, failures and latency only. The optional private worker toggle sends Arrow data through Redis to Celery. It is disabled for Case review. Only enable on a trusted private network, with nonsensitive files. The application does not provide per-user database access controls. Redis is ephemeral, with no published broker port. Results expire after five minutes. Use local execution for payloads above 32 MiB. Use the same Compose command with down instead of up --build to stop without deleting PostgreSQL volumes.

The optional private-fargate.yml CloudFormation template expects an existing private cluster, dedicated internal target group with /_stcore/health, authentication at the load balancer, restricted security group, execution role, private subnets with ECR and log connectivity and a pinned amd64 ECR image. It starts one session-only task. Review image contents, permissions, logging, privacy and cost before deploying. No image or user data was published. The template and Compose configuration were parsed locally, not deployed.
