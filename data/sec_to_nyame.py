"""
Turns SEC "company facts" files (official XBRL data every public company files) into linked tables
that Nyame's Explore page can read.

Download one JSON per company from https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json
(JPMorgan is CIK0000019617), put them in one folder, then run:

    python3 data/sec_to_nyame.py <folder with the JSON files> <output folder>

Output (all real numbers from the filings):
    companies.csv       cik, ticker, name
    filings.csv         one row per 10-K / 10-Q filing (accession number, form, date filed)
    metrics.csv         what each figure means (SEC's own label and definition)
    annual_figures.csv  one row per company, year and metric, with the filing it came from
"""
import csv
import json
import os
import sys

TICKERS = {19617: "JPM", 70858: "BAC", 831001: "C", 72971: "WFC", 886982: "GS", 895421: "MS"}
METRICS = [  # (us-gaap name, unit, short name)
    ("Revenues", "USD", "total revenue"),
    ("RevenuesNetOfInterestExpense", "USD", "revenue net of interest expense"),
    ("InterestIncomeExpenseNet", "USD", "net interest income"),
    ("NoninterestExpense", "USD", "noninterest expense"),
    ("ProvisionForLoanLeaseAndOtherLosses", "USD", "provision for credit losses"),
    ("NetIncomeLoss", "USD", "net income"),
    ("EarningsPerShareDiluted", "USD/shares", "diluted EPS"),
    ("Assets", "USD", "total assets"),
    ("Liabilities", "USD", "total liabilities"),
    ("StockholdersEquity", "USD", "shareholders' equity"),
    ("Deposits", "USD", "deposits"),
]


def annual_value(entry):
    """True for a full-year figure (frame CY2023) or a year-end balance (frame CY2023Q4I) from a 10-K."""
    frame = entry.get("frame", "")
    return entry.get("form") == "10-K" and (
        (frame.startswith("CY") and len(frame) == 6) or (frame.startswith("CY") and frame.endswith("Q4I")))


def convert(in_folder, out_folder):
    os.makedirs(out_folder, exist_ok=True)
    companies, filings, metrics, figures = [], {}, {}, []
    for name in sorted(os.listdir(in_folder)):
        if not name.lower().endswith(".json"):
            continue
        with open(os.path.join(in_folder, name)) as f:
            data = json.load(f)
        cik = int(data["cik"])
        companies.append({"cik": cik, "ticker": TICKERS.get(cik, ""), "name": data.get("entityName", "")})
        gaap = data.get("facts", {}).get("us-gaap", {})
        for concept, unit, short in METRICS:
            fact = gaap.get(concept)
            if not fact:
                continue
            metrics[short] = {"metric": short, "sec_name": concept, "unit": unit,
                              "sec_label": fact.get("label", ""),
                              "definition": (fact.get("description") or "").replace("\n", " ")}
            for e in fact.get("units", {}).get(unit, []):
                accn = e.get("accn")
                if accn and e.get("form") in ("10-K", "10-Q"):
                    filings[accn] = {"accession": accn, "cik": cik, "form": e["form"], "filed": e.get("filed", ""),
                                     "fiscal_year": e.get("fy", ""), "fiscal_period": e.get("fp", "")}
                if not annual_value(e):
                    continue
                value = e["val"]
                figures.append({
                    "cik": cik, "year": e["frame"][2:6], "metric": short,
                    "value": value if unit != "USD" else round(value / 1e6, 1),
                    "in": "dollars per share" if unit != "USD" else "USD millions",
                    "period_end": e.get("end", ""), "accession": accn})

    def save(name, rows):
        if not rows:
            return
        with open(os.path.join(out_folder, name), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    # The SEC repeats the same figure in later filings; keep the first filing that reported it.
    seen, unique = set(), []
    for row in sorted(figures, key=lambda r: (r["cik"], r["metric"], r["year"], r["accession"])):
        key = (row["cik"], row["metric"], row["year"])
        if key not in seen:
            seen.add(key)
            unique.append(row)
    save("companies.csv", companies)
    save("filings.csv", sorted(filings.values(), key=lambda r: (r["cik"], r["filed"])))
    save("metrics.csv", list(metrics.values()))
    save("annual_figures.csv", unique)
    return len(companies), len(filings), len(unique)


if __name__ == "__main__":
    print("companies, filings, figures:", convert(sys.argv[1], sys.argv[2]))
