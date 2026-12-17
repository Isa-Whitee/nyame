# Nyame

Nyame turns messy, scattered data into one connected picture. Drop in a pile of files and it works out
what's in them, links them together, draws the links, and flags what doesn't add up, with every finding
traced back to the file and line it came from.

Named after Nyame, the all-seeing sky god of the Akan peoples.

**Try it live:** https://nyame-data.streamlit.app (no install needed)

![Nyame watching, before any data is given to him](docs/images/nyame_watching.jpg)

## What it does

The app is one page, the **Data workspace**. Its emblem is an all-seeing eye in a sun of rays, and the
eye follows your mouse.

### Nyame's sight
Every thing in your data (a row, a person, a place, an email, an amount) becomes a point of light in the
body of Nyame himself: a colossal figure with a crown of sun rays, open arms and two giant eyes that
follow your mouse anywhere on the page, and blink.

- **Click a point:** Nyame turns his gaze to it, its links light up in gold, and the inspector shows what it
  is and everything it touches, with the file and row behind each link.
- **Form: Nyame → Web:** the points fly out of his body into one glowing cloud per kind of thing, labeled,
  with the links between them drawn.
- **View panel:** colour themes (Original, Gold, Ocean, Forest, Lava, Aurora, Mono), turning and speed,
  links, dust and point size. Drag to turn him, scroll to zoom, search to find anything.
- A **Network** look (the classic node-and-link canvas) is one click away.

![Nyame looking at the keycard reader and everything it touches](docs/images/nyame_sees.jpg)

### The workspace
- **Ingest anything:** CSV/TSV/pipe files, JSON and JSON Lines (nested fields are flattened), Excel (every sheet),
  Parquet, Feather, XML, HTML tables, SQLite databases (every table), PDFs, notes and logs, or pasted text.
  Every column gets its real type (numbers, dates, true/false), and free text is mined for **entities**:
  names, emails, phone numbers, links, money, dates, times, IP addresses and coordinates.
  Broken, empty and binary files are reported, never silently skipped.
- **Pipeline builder:** filter, select, rename, change type, new column from a formula, fill blanks,
  find and replace, extract entities, split, explode, dedupe, sort, group and summarize, pivot, join, stack,
  sample. Each step shows rows in and out; save the result as a new dataset, or download the recipe and
  replay it on other data.
- **Object graph:** linked records across datasets (joins discovered from shared values, even when the
  columns have different names), entities that bridge files, or the data model.
- **Analyze, search, lineage, export:** bar, histogram, over-time, scatter, heatmap and map charts with
  automatic insights (outliers, dominant values, blanks, duplicates); search every cell of every dataset;
  a lineage graph of where each dataset came from; export to CSV, JSON, Excel or Parquet.

### Engines underneath
The case-analysis engine (timelines and contradictions from sightings, tips and statements) and the
document-comparison engine are still in `src/` with their tests, and case analysis still runs in the
terminal: `python3 src/analyze.py`. All case data in this repository is **fictional**, made up for testing.

## Run it

**Easiest:** download this repo (green **Code** button, then **Download ZIP**), unzip it, and double-click
`start_nyame.command` (Mac) or `start_nyame.bat` (Windows). You need Python 3 installed.
On a Mac, if it says the file can't be opened, right-click it and choose **Open**.

Or from a terminal:

```
python3 -m pip install -r requirements.txt
streamlit run src/app.py        # the dashboard
python3 src/analyze.py          # case analysis in the terminal
```

## Tests

```
python3 -m pip install -r requirements-dev.txt
python3 -m pytest
```

63 tests cover time and date parsing, reading sentences, column profiling, link discovery, the join rule,
clash detection, the link graph, and the example cases. Every bug found during development has a test.

## How it's built

```
src/ingest.py      list every file in a folder
src/detect.py      decide what each file is from its contents
src/normalize.py   turn messy tables into clean, labeled records
src/extract.py     pull times, clothing and vehicles out of text
src/analyze.py     timeline, conflict flags, connected details (case analysis)
src/explore.py     the general engine for any tables
src/documents.py   facts from any document, and whether the documents agree
src/pdf_text.py    reads the text out of PDFs, page by page
src/graph.py       the data as a web of linked things
src/intake.py      reads any file or pasted text into typed tables, and finds entities in text
src/pipeline.py    replayable pipeline steps, column profiles, search
src/nyame_view.py  Nyame's sight: the data as points of light in Nyame's body, eyes that follow you
src/graph_view.py  the classic network canvas (vis-network)
src/emblem.py      the all-seeing-eye emblem (original SVG)
src/app.py         the dashboard (src/views/workspace_view.py)
tests/             pytest tests
data/raw/          fictional example cases
data/examples/     example datasets (class schedule; real 2013 NYC flights)
```

## Ground rules

- No profiles of private individuals and no suspect identification. Every flag is for human review,
  never a conclusion.
- Each visitor's uploads stay private to their own session.
- Text from uploaded files is escaped before it reaches the browser.

## Known limits

- Scanned PDFs have no text inside, so they are listed as needing OCR. Images are kept as file records only.
- Links on exact values: `PHYS 351` and `Physics 351` don't match yet.
- No time zones yet: flight arrival times are local to the destination.
- In statements, it finds times, clothing and vehicles, not yet places or people.
