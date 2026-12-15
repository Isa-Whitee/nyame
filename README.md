# Nyame

Nyame turns a folder of messy case documents into a clean, source-linked picture of a case:
a timeline, flagged contradictions and a map of connections.

Named after Nyame, the all-seeing sky god of the Akan peoples.

**All data in this repository is synthetic. Every person, place and event is fictional.**

## Status

- [x] Layer 1: ingest. Reads every TXT and CSV file in a case folder and its subfolders,
      finds images, handles any capitalization and warns about empty files.
- [x] Layer 2: normalize. Messy column names, shorthand, clothing and 7 time formats become clean records with file and line kept
- [x] Layer 3: analyze. One timeline, plus rule-based flags for place, clothing and time conflicts
- [ ] Layer 4: relationship graph
- [x] Layer 5 (first version): Streamlit dashboard with a visual timeline and flag cards

## Run it

From the project folder:

```
python3 -m pip install -r requirements.txt
streamlit run src/app.py        # the dashboard
python3 src/analyze.py          # the same results in the terminal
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
