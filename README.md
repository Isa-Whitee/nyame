# Nyame

**Nyame is data extraction software for comparing records across files.** Upload spreadsheets, reports or logs, and Nyame turns them into searchable tables. It highlights missing details, repeated records and values that disagree, then shows you where to look in the source material.

[Try the live demo](https://nyame-data.streamlit.app/) · [Read the review guide](docs/file-review.md) · [Run locally](#run-locally)

## Try it with two files

Open **PC shop** on the home page. Nyame loads a fictional shop’s [orders](data/raw/shop_MOCK/orders.csv) and [payments](data/raw/shop_MOCK/payments.csv). Both files use order IDs, so you can check whether the records agree.

| What Nyame finds | Where to look | What you still need to verify |
| --- | --- | --- |
| Order `O-102` lists 3 units at $85 each. The subtotal is $285, which is $30 above the calculated $255. | Orders, row 2 | Does the invoice include a fee, or is the subtotal wrong? |
| Order `O-104` appears twice with identical details. | Orders, rows 4 and 5 | Did the export repeat a row, or were there two purchases? |
| A $140 payment for `O-107` has no matching order. | Payments, row 5 | Do both exports cover the same dates? |

Open **File review → Red flags**, select a finding and inspect the matching rows. You can add a note, mark the finding as checked and download a plain-text brief or JSON log. Nyame leaves the original files unchanged.

## What happens if you upload a criminal case?

Choose **Case file** to try fictional witness statements, phone records and a door log. In **Case review**, Nyame shows **Evidence gaps** and questions to verify.

The sample [door log](data/raw/case_MOCK-031_homicide/door_log.tsv) records a keycard entry at `9:05 PM`. Nyame flags that row and two others because the clock readings have no date. A fourth row records a door alarm at `nite`. Nyame preserves that wording and flags the time as unclear.

**What can you conclude?** The log records a card event. It cannot tell you who held the card, whether the alarm happened before or after the entry, or whether a witness was truthful. Nyame cannot authenticate evidence, identify a suspect, establish guilt or solve a case. Do not use it to profile private individuals.

**The web** lets you follow shared values between records. Select a connection to inspect its sources. Two records that mention the same name may refer to different people.

![Nyame’s interactive web showing how records connect through shared values](docs/images/the_web.jpg)

## What gets extracted

| Input | What you can inspect |
| --- | --- |
| CSV, TSV, Excel, HTML tables, SQLite, Parquet and Feather | Rows and columns, with separate datasets for sheets or tables |
| JSON, JSON Lines and XML | Structured records with nested fields flattened where possible |
| Text-based PDFs, notes, Markdown and logs | Readable lines with source references, including PDF page numbers where available |
| Text within records | Possible names, email addresses, phone numbers, dates, times, amounts, URLs, IP addresses and coordinates |

Nyame suggests a review type from file names, columns and text excerpts. You can change it. **General** checks data quality. **Commercial** checks amounts and order IDs. **Case review** highlights evidence gaps. **Maintenance** looks for recurring faults. **Research** checks sample IDs and unusual measurements. Each mode applies different checks to the same extracted records.

## Where the results can be incomplete

- **Scans and images.** Nyame has no built-in OCR. A scan without a text layer needs OCR before Nyame can read it. Image uploads appear as file records.
- **Names and places.** Pattern matching can miss names or mistake ordinary phrases for names. Nyame cannot reliably identify everyone or every location mentioned in a statement.
- **Dates and times.** The timeline can infer a date or AM/PM from context. It does not reliably reconcile time zones. Check original timestamps before putting events in order.
- **Connections.** The web samples up to 2,500 rows and lines across files. It can miss later records and spelling variants such as `PHYS 351` and `Physics 351`. **Compare records → Similar labels** suggests possible matches without merging them.
- **Missing matches.** Automatic ID comparisons require exactly two original tables with the same recognized ID field. A missing match means Nyame did not find it in those imports.
- **Source references.** Imported row numbers can differ from physical file lines because parsing can remove headers, blank rows or malformed entries. Keep the originals. A clean review does not guarantee a complete import.

## Before uploading sensitive records

Use the fictional samples on the public demo. Uploaded files go to the Streamlit server, even if you run a language model locally. The app keeps working data in each visitor’s session by default. A configured database can store shared workspaces.

Extraction and rule-based checks work without an AI key. If you choose a cloud assistant, it can receive excerpts of your records and your question. For confidential material, use an authorized private installation and check the storage and provider settings first.

## Run locally

Install Python 3 and download or clone the repository. From the project folder, run

```bash
python3 -m pip install -r requirements.txt
python3 -m streamlit run src/app.py --server.address 127.0.0.1
```

Alternatively, use `start_nyame.command` on macOS or `start_nyame.bat` on Windows. For a local PostgreSQL workspace, run `docker compose up` and open [localhost:8501](http://localhost:8501).

<details>
<summary>Developer guide, optional tools and tests</summary>

- [File intake](src/intake.py) reads files and extracts candidate values. [Review rules](src/review.py) flag records and retain references. [Comparison tools](src/investigate.py) handle indexed search, label matching, graph paths and pipeline replay.
- **Clean up** lets you filter, join and reshape tables. **Charts & search** explores values across datasets. **Save & history** exports CSV, Excel, JSON or Parquet and tracks derived tables.
- **Ask Nyame** supports local Ollama and optional cloud providers. On macOS, inspect [the Ollama launcher](Nyame-Ollama.command) before running it. It can install Ollama, download models and allow the hosted app to contact the local service.
- [Review guide](docs/file-review.md) covers the optional worker queue, monitoring and deployment settings.
- [Pipeline benchmarks](docs/benchmarks.md) include file parsing and database operations. [Review benchmarks](docs/review-benchmarks.md) time checks on tables already in memory.

```bash
python3 -m pip install -r requirements-dev.txt
python3 -m pytest -q
```

</details>
