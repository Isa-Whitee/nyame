# Nyame

Nyame turns a folder of messy case documents into a clean, source-linked picture of a case:
a timeline, flagged contradictions and a map of connections.

Named after Nyame, the all-seeing sky god of the Akan peoples.

**All data in this repository is synthetic. Every person, place and event is fictional.**

## Status

- [x] Layer 1: ingest. Reads every TXT and CSV file in a case folder and its subfolders,
      finds images, handles any capitalization and warns about empty files.
- [ ] Layer 2: structured records and normalized times
- [ ] Layer 3: timeline and contradiction flags
- [ ] Layer 4: relationship graph
- [ ] Layer 5: Streamlit dashboard

## Run it

From the project folder:

```
python3 src/ingest.py
```

## Project structure

```
data/raw/        synthetic case folders (clean and messy versions)
data/processed/  cleaned records (coming in Layer 2)
src/             the code, one file per layer
tests/           automated tests
docs/            plan and project brief
```

## Ground rules

Synthetic data only during development. No profiles of private individuals, no suspect
identification. Every flag is for human review, never a conclusion.
