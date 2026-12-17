# Nyame

Nyame turns messy, scattered data into one connected picture. Drop in a pile of files and it works out
what's in them, links them together, draws the links, and flags what doesn't add up, with every finding
traced back to the file and line it came from.

Named after Nyame, the all-seeing sky god of the Akan peoples.

**Try it live:** https://nyame-data.streamlit.app (no install needed)

![Link graph of a fictional case](docs/images/case_graph.png)

## What it does

### Data workspace (new)
The home page. Bring in **any** data and work with it in one place, like an operations console.

- **Ingest anything:** CSV/TSV/pipe files, JSON and JSON Lines (nested fields are flattened), Excel (every sheet),
  Parquet, Feather, XML, HTML tables, SQLite databases (every table), PDFs, notes and logs, or pasted text.
  Every column gets its real type (numbers, dates, true/false), and free text is mined for **entities**:
  names, emails, phone numbers, links, money, dates, times, IP addresses and coordinates.
  Broken, empty and binary files are reported, never silently skipped.
- **Pipeline builder:** filter, select, rename, change type, new column from a formula, fill blanks,
  find and replace, extract entities, split, explode, dedupe, sort, group and summarize, pivot, join, stack,
  sample. Each step shows rows in and out; save the result as a new dataset, or download the recipe and
  replay it on other data.
- **Object graph:** linked records across datasets (joins discovered from shared values), entities that
  bridge files, or the data model, on an interactive investigation canvas: click a node for its properties
  and every link with the file and row behind it, double-click to isolate its neighborhood, search, filter
  kinds from the legend, switch to a left-to-right layout, export a PNG.
- **Analyze, search, lineage, export:** bar, histogram, over-time, scatter, heatmap and map charts with
  automatic insights (outliers, dominant values, blanks, duplicates); search every cell of every dataset;
  a lineage graph of where each dataset came from; export to CSV, JSON, Excel or Parquet.

### Explore any data
Upload any tables (CSV, TSV, JSON). Nobody tells Nyame the structure.

1. **Profiles every column** from its values: time, time stored as a number (`517` = 5:17), date, number,
   days of the week (`MWF`, `Tue/Thu`, `Sat`), ID key, shared thing, or free text.
2. **Discovers links between files** by comparing values, even when the columns have different names
   (`flights.origin` and `flights.dest` both link to `airports.faa`).
3. **Follows links like a database join**, using only the row where a value is unique.
4. **Finds clashes:** two rows that overlap in time while sharing something that can't be in two places
   at once (a room, an employee, an aircraft). You choose which things count.

**Tested on real public data:** 930 NYC departures on February 8, 2013, the day the Nemo blizzard hit
(U.S. BTS, FAA and NOAA data via the open `nycflights13` dataset). Nyame found the 7 joins across 5 files
on its own and flagged **18 aircraft booked on two flights at the same time**. Each one turned out to be a
flight that flew plus a cancelled flight still assigned to the same plane.

| Data model it built | Everything linked to aircraft N613JB | Aircraft clashes over the day |
|---|---|---|
| ![](docs/images/explore_model.png) | ![](docs/images/explore_focus.png) | ![](docs/images/explore_time.png) |

### Compare documents
Upload any mix of files (PDF, text, CSV, JSON) and Nyame checks whether they **add up**.

1. **Pulls out the facts** in each file: names, companies and schools, job titles, date ranges, GPA,
   emails, phone numbers, links and dollar amounts, each with its file, page and line.
2. **Matches the same fact across files**, even when it's written differently
   (`Brightline Robotics` and `Brightline Robotics Inc`; `Jun 2025` and `June 2025`).
3. **Pins each date and job title to the company it belongs to**, using where it sits on the page.
4. **Flags what doesn't add up:** the same company with different dates or a different title, or two
   different GPAs, emails or phone numbers. It also lists what only one file says.

Example: a resume against the same person's LinkedIn profile (saved as a PDF). Nyame only compares the
files it's given; it never looks anyone up online.

### Case analysis
For investigation files (sightings, tips, statements, notes, in any format and with any file names):

- decides what each file is by **reading it**, not by its name
- pulls times, clothing and vehicles out of plain-English statements
  (`"like 830? maybe 8:45... changed into his red hoodie"` becomes 8:30 PM, approximate, red hoodie)
- builds one timeline and flags contradictions between sources for **human review**
- connects sightings, tips and statements that share a detail
- reports every empty, broken, duplicate or unsupported file instead of skipping it silently

| Overview | Focus: everything linked to the keycard reader |
|---|---|
| ![](docs/images/case_overview.png) | ![](docs/images/case_graph_focus.png) |

All case data in this repository is **fictional**, made up for testing.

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
src/graph_view.py  draws the graph (vis-network)
src/app.py         the dashboard (pages in src/views/)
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

- Reads CSV, TSV, JSON, plain text and text PDFs (every finding keeps its page and line). Scanned PDFs
  have no text inside, so they are listed as needing OCR. Not yet Excel or images.
- Links on exact values: `PHYS 351` and `Physics 351` don't match yet.
- No time zones yet: flight arrival times are local to the destination.
- In statements, it finds times, clothing and vehicles, not yet places or people.
