# Nyame

Nyame turns messy, scattered data into one connected picture. Drop in a pile of files and it works out
what's in them, links them together, draws the links, and flags what doesn't add up, with every finding
traced back to the file and line it came from.

Named after Nyame, the Akan sky god who sees everything.

**Try it live:** https://nyame-data.streamlit.app (no install needed)

![The web: everything in the files as one nebula around its main topic](docs/images/the_web.jpg)

## What it does

The app has a home page and five numbered pages, in the order you'd use them. Each page starts with a
one-line explanation simple enough for a five-year-old, with a folded "How do I use this page?" beneath it.

**Home.** Nyame's head, made of points of light, in 3D. Drag to circle him any way: over the top, under,
behind. His eyes follow your mouse anywhere on the page; turn him away and they're gone.

**1 · Bring in data.** Upload any mix of files, paste text, or load the practice files (a made-up case).
CSV/TSV, JSON and JSON Lines (nested fields flattened), Excel (every sheet), Parquet, Feather, XML, HTML
tables, SQLite (every table), PDFs, notes and logs. Every column gets its real type, and writing is mined
for names, emails, phones, links, money, dates, times, IPs, coordinates and plates. Broken, empty and
binary files are reported, never silently skipped.

**2 · The web.** Everything imported, drawn as one nebula:
- **The bright core is the main topic**: the person or place that shows up across the most files
  (people and places are preferred over attributes like a coat colour). Pick another from the list to put
  it in the middle instead.
- **Every other point is one thing** (a person, a place, an ID) **or one record** (a row, a line of a
  statement), on a tilted orbit ring. One ring per file or kind of thing; the groups closest to the topic
  orbit nearest. Comets of light circle the rings; thin lines are the links.
- **Click a point or a line.** A finger made of the nebula's own light presses the glass where you
  clicked, leaving a print; two eyes form at the top and their gaze lights up the chain back to the core.
  The **connection analysis** panel shows:
  - the **link chain** from the topic to what you clicked, and how each step links;
  - a plain-language **summary** ("connects to Marcus Bell in 5 links, through Harlow Books…");
  - a **timeline, oldest first**, of every record behind it, each tagged with its source file and row or
    line, with the chain's names highlighted. Times written without a day are placed on the day the files
    mostly talk about (and marked), and a bare "8:30" follows the files' own am/pm habit;
  - sources, properties, and **Copy brief** (the whole read-out as text).
- **⌘/Ctrl-click** to light up several webs at once: one finger per web, one merged timeline tagged A, B,
  C…, and where the chains meet.
- Left-drag spins it any way, right-drag moves it, scroll zooms; **F** focuses, **R** resets, **Esc**
  clears. **Customize** sets colour, glow, point and label size, links, rings, light trails, spin, stars.

![Clicking a point: the finger, the gaze, the chain and the timeline](docs/images/connection_story.jpg)

![Two webs read together on one timeline](docs/images/two_webs.jpg)

**3 · Clean up.** A pipeline builder: filter, select, rename, change type, formula columns, fill blanks,
find and replace, extract entities, split, explode, dedupe, sort, group and summarize, pivot, join, stack,
sample. Each step shows rows in and out; save the result as a new table, or download the recipe and replay it.

**4 · Charts & search.** Bar, histogram, over-time, scatter, heatmap and map charts with quick insights
(outliers, dominant values, blanks, duplicates), and one search box across every cell of every table.

**5 · Save & history.** Download to CSV, JSON, Excel or Parquet, and a family tree of where each table
came from.

Everything lives in the visitor's own session: nothing is stored, and no visitor sees another's data.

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

Tests cover reading any file, pipelines, the web and its timelines (oldest first, am/pm guessing, no
text from a file able to break out of the page), time and date parsing, reading sentences, column profiling, link discovery, the join rule,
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
src/web.py         one web from every dataset: things, records, links, the main topic, the story of a connection
src/nebula_view.py the web drawn as a nebula: rings, comets, the finger, the gaze, the connection analysis
src/head_view.py   the home page's 3D head, made of points of light
src/workspace.py   what every page shares: the visitor's datasets, the explain-it-simply box
src/graph_view.py  the classic network canvas (vis-network)
src/emblem.py      the eye emblem (original SVG)
src/app.py         the dashboard; one file per page in src/views/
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
