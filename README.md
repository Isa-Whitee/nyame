# Nyame

Nyame turns a folder of messy case documents into a clean, source-linked picture of a case:
a timeline, flagged contradictions and a map of connections.

Named after Nyame, the all-seeing sky god of the Akan peoples.

**All data in this repository is synthetic. Every person, place and event is fictional.**

## Status

- [x] Upload any mix of files in the dashboard, or open a saved case folder
- [x] Detect what each file is by its content, not its name: sightings tables, tips tables, documents, images
- [x] Read CSV, TSV, JSON and plain text; report empty, broken and unsupported files instead of skipping them
- [x] Normalize messy columns, shorthand, clothing, vehicles and 7+ time formats into clean records
- [x] Pull times, clothing and vehicles out of plain-English statements and notes
- [x] One timeline, with rule-based flags for place, clothing and time conflicts
- [x] Connect sightings, tips and statements that share a detail (same clothing, same vehicle)
- [x] Streamlit dashboard: timeline chart, flags, connections, tips, data problems
- [ ] Places and people in plain text, SQLite storage and search, relationship graph, PDF and images

## Run it

From the project folder:

```
python3 -m pip install -r requirements.txt
streamlit run src/app.py        # the dashboard
python3 src/analyze.py          # the same results in the terminal
```

## Project structure

```
data/raw/        synthetic example cases (clean and messy versions)
data/uploads/    files uploaded in the dashboard (kept off GitHub)
src/ingest.py    Layer 1: list every file in a case folder
src/detect.py    Layer 1b: decide what each file is from its contents
src/normalize.py Layer 2: turn messy tables into clean records
src/extract.py   Layer 2b: pull times, clothing and vehicles out of text
src/analyze.py   Layer 3: timeline, conflict flags, connected details
src/app.py       Layer 5: the dashboard
tests/           automated tests
docs/            plan and project brief
```

## Ground rules

Synthetic data only during development. No profiles of private individuals, no suspect
identification. Every flag is for human review, never a conclusion.
