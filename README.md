# Nyame

**Nyame pulls data out of your files and checks whether the records agree.** Throw in spreadsheets,
reports or logs and it turns them into tables you can search. Then it points out what's missing, what's
repeated and what doesn't match, and shows you exactly where to look in the originals.

[Try the live demo](https://nyame-data.streamlit.app/) · [Review guide](docs/file-review.md) · [Run it yourself](#run-it-yourself)

## Quick try: two files

Hit **PC shop** on the home page. It loads a made-up shop's [orders](data/raw/shop_MOCK/orders.csv) and
[payments](data/raw/shop_MOCK/payments.csv). Both use order IDs, so you can see if they line up.

| What Nyame spots | Where | What you still have to figure out |
| --- | --- | --- |
| `O-102` is 3 units at $85, but the subtotal says $285, which is $30 more than $255. | Orders, row 2 | Is there a fee, or is the subtotal just wrong? |
| `O-104` shows up twice, exactly the same. | Orders, rows 4 and 5 | Did the export double a row, or were there really two orders? |
| There's a $140 payment for `O-107` with no order. | Payments, row 5 | Do both exports cover the same dates? |

Go to **File review → Red flags**, pick one and look at the matching rows. You can leave a note, mark it
as checked, and download a plain-text brief or a JSON log. Your original files never get changed.

## What about a criminal case?

Pick **Case file** to try some made-up witness statements, phone records and a door log. In **Case review**
Nyame shows **Evidence gaps** and questions worth checking.

The sample [door log](data/raw/case_MOCK-031_homicide/door_log.tsv) has a keycard entry at `9:05 PM`. Nyame
flags it and two other rows because the times have no date. Another row has a door alarm at `nite`, so
Nyame keeps that wording and marks the time as unclear.

**So what does that actually tell you?** That a card was used. Not who had the card, not whether the alarm
went off before or after, and not whether a witness was telling the truth. Nyame can't verify evidence,
pick out a suspect, decide who's guilty or solve a case. Don't use it to profile private people.

**The web** lets you follow shared values from record to record. Click a connection to see where it came
from. Heads up: two records with the same name might be about two different people.

![Nyame's interactive web showing how records connect through shared values](docs/images/the_web.jpg)

## What it can read

| Files | What you get |
| --- | --- |
| CSV, TSV, Excel, HTML tables, SQLite, Parquet, Feather | Rows and columns, with each sheet or table as its own dataset |
| JSON, JSON Lines, XML | Records, with nested fields flattened when it can |
| Text PDFs, notes, Markdown, logs | Lines you can trace back, with PDF page numbers when there are any |
| Text inside records | Possible names, emails, phone numbers, dates, times, amounts, links, IPs and coordinates |

Nyame guesses what kind of review you want from file names, columns and text, and you can change it.
**General** checks data quality, **Commercial** checks amounts and order IDs, **Case review** looks for
evidence gaps, **Maintenance** looks for repeat faults, and **Research** checks sample IDs and weird
measurements. Same records, different checks.

## Where it can miss stuff

- **Scans and images.** No built-in OCR, so a scan without a text layer needs OCR first. Images just show up
  as file records.
- **Names and places.** Pattern matching can miss names or think a normal phrase is a name. It won't catch
  everyone or every place in a statement.
- **Dates and times.** The timeline can guess a date or AM/PM from context, and it doesn't really handle
  time zones. Check the original timestamps before you put things in order.
- **Connections.** The web samples up to 2,500 rows and lines, so it can miss later records and spelling
  differences like `PHYS 351` vs `Physics 351`. **Compare records → Similar labels** suggests possible
  matches without merging them.
- **Missing matches.** ID comparisons only run on exactly two original tables with the same ID field. "No
  match" just means Nyame didn't find one in those imports.
- **Row numbers.** They can be off from the real file lines, since headers, blank rows and broken entries
  can get dropped. Keep your originals. A clean review doesn't mean nothing was missed.

## Got sensitive files?

Stick to the made-up samples on the public demo. Anything you upload goes to the Streamlit server, even if
your AI model runs locally. By default your data stays in your own session, but a connected database can
store shared workspaces.

You don't need an AI key for the extraction or the checks. If you turn on a cloud assistant, it can see
bits of your records and your question. For confidential stuff, run your own approved install and check the
storage and provider settings first.

## Run it yourself

Get Python 3, download or clone the repo, then from the project folder:

```bash
python3 -m pip install -r requirements.txt
python3 -m streamlit run src/app.py --server.address 127.0.0.1
```

Or just double-click `start_nyame.command` (Mac) or `start_nyame.bat` (Windows). Want PostgreSQL too? Run
`docker compose up` and open [localhost:8501](http://localhost:8501).

<details>
<summary>For developers: extras and tests</summary>

- [File intake](src/intake.py) reads files and pulls out values. [Review rules](src/review.py) flag records
  and keep track of where they came from. [Comparison tools](src/investigate.py) do search, label matching,
  graph paths and pipeline replay.
- **Clean up** filters, joins and reshapes tables. **Charts & search** lets you poke around across datasets.
  **Save & history** exports CSV, Excel, JSON or Parquet and keeps track of where each table came from.
- **Ask Nyame** works with local Ollama and optional cloud providers. On a Mac, take a look at
  [the Ollama launcher](Nyame-Ollama.command) before running it. It can install Ollama, download models
  and let the hosted app talk to your local copy.
- The [review guide](docs/file-review.md) covers the optional worker queue, monitoring and deployment.
- [Pipeline benchmarks](docs/benchmarks.md) cover file parsing and database stuff.
  [Review benchmarks](docs/review-benchmarks.md) time the checks on tables already loaded.

```bash
python3 -m pip install -r requirements-dev.txt
python3 -m pytest -q
```

</details>
