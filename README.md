# Nyame

Nyame turns messy, scattered data into one connected picture. Two parts:

- **Explore any data:** drop in any tables (CSV, TSV, JSON). Nyame works out what every column holds,
  discovers which files describe the same things, links them into one model, draws the links as a graph,
  and finds clashes (two things overlapping in time while sharing a room, a person, a vehicle).
- **Case analysis:** for investigation files (sightings, tips, statements), it builds a timeline,
  flags contradictions between sources and connects shared details.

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
- [x] Link graph: events, places, sources, clothing, vehicles, tips, statements and flags as one interactive web, with focus on any one thing
- [x] Streamlit dashboard (dark theme, tabs): overview, link graph, timeline, flags, connections, tips, files and problems
- [x] General engine: profiles any table, discovers links between files (ID columns too), follows links like a database join, finds double-bookings, time view
- [x] Tested on real public data: 930 NYC departures on the Feb 8, 2013 blizzard day (BTS/FAA/NOAA via nycflights13)
- [ ] Places and people in plain text, per-person rules, SQLite storage and search, PDF and images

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
src/graph.py     Layer 4: the case as a web of linked things
src/graph_view.py draws the graph for the dashboard
src/explore.py   the general engine for any tables
src/app.py       the dashboard (pages in src/views/)
data/examples/   sample datasets for Explore any data
tests/           automated tests
docs/            plan and project brief
```

## Ground rules

Synthetic data only during development. No profiles of private individuals, no suspect
identification. Every flag is for human review, never a conclusion.
