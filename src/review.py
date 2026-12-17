"""Local checks on parsed records. No external APIs or source modifications."""

import base64
import re
import time

import numpy as np
import pandas as pd

MODES = ["General", "Commercial", "Case review", "Maintenance", "Research"]
CLOCK = r"(?i)\b(?:[01]?\d|2[0-3]):[0-5]\d(?:\s*[ap]m)?\b|\b(?:1[0-2]|[1-9])\s*[ap]m\b"
DATE = r"\b(?:19|20)\d\d\b|\b\d{1,2}[-/]\d{1,2}\b"
QUALIFIER = r"(?i)\b(?:approx(?:imately)?|around|roughly|maybe|unsure|uncertain|unclear|possibly|unconfirmed|unknown|not sure|i think)\b|~\d"


def fields(frame):
    return {re.sub("[^a-z0-9]", "", str(c).lower()): c for c in frame}


def suggest(data):
    labels = " ".join(str(d["source"]) for d in data.values()).lower()
    keys = set().union(*(fields(d["frame"]) for d in data.values()))
    if re.search(
        "witness|interview|case[_ -]|statement|door_log|phone_records|evidence|police", labels
    ) or keys & {"caseid", "evidenceid", "witness", "seenby"}:
        return "Case review"
    excerpts = " ".join(
        " ".join(d["frame"]["text"].head(20).astype(str))[:1800]
        for d in data.values()
        if d["kind"] == "document" and "text" in d["frame"]
    ).casefold()
    if re.search(r"\b(witness|homicide|police report|evidence log|missing person|affidavit)\b", excerpts):
        return "Case review"
    if re.search(r"\b(work order|preventive maintenance|equipment fault)\b", excerpts):
        return "Maintenance"
    if re.search(r"\b(invoice|payment|purchase order|stockout|chargeback)\b", excerpts):
        return "Commercial"
    if keys & {"worktype", "failuremode", "wonumber", "downtimeh", "assettag"}:
        return "Maintenance"
    if keys & {"orderid", "invoiceid", "unitprice", "revenue", "paymentstatus", "transactionid", "sales"}:
        return "Commercial"
    if keys & {"sampleid", "experiment", "replicate", "measurement"}:
        return "Research"
    return "General"


def blank(s):
    if pd.api.types.is_numeric_dtype(s) or pd.api.types.is_datetime64_any_dtype(s):
        return s.isna()
    return s.isna() | s.astype("string").str.strip().eq("").fillna(True)


def numeric(s):
    if not pd.api.types.is_numeric_dtype(s):
        s = pd.to_numeric(s.astype("string").str.replace(r"^[£$€]\s*", "", regex=True), errors="coerce")
    return s.astype(float)


class Review:
    def __init__(self, name, dataset, mode):
        self.name, self.mode = name, mode
        self.f = dataset["frame"]
        self.keys = fields(self.f)
        self.flags, self.checks = [], []

    def col(self, names):
        return next((self.keys[k] for k in names.split() if k in self.keys), None)

    def check(self, title, mask, why, action, question="", columns=(), high=False):
        self.checks.append(title)
        values = pd.Series(mask).fillna(False).to_numpy(dtype=bool)
        pos = np.flatnonzero(values)
        if len(pos):
            self.flag(
                title,
                why,
                question if self.mode == "Case review" else action,
                int(len(pos)),
                (pos[:12] + 1).tolist(),
                columns,
                high,
            )
            if len(pos) > 12:
                self.flags[-1]["_bitmap"] = base64.b64encode(np.packbits(values)).decode()

    def flag(self, title, why, follow, count=0, rows=None, columns=(), high=True):
        self.flags.append(
            dict(
                dataset=self.name,
                title=title,
                count=count,
                rows=rows or [],
                why=why,
                follow=follow,
                columns=list(map(str, columns)),
                priority="Review" if high else "Check",
            )
        )

    def inspect(self, d):
        f = self.f
        if f.empty or d["kind"] == "file":
            self.flag(
                "No readable records",
                str(d.get("note") or "Empty source"),
                "Is there a legible original?"
                if self.mode == "Case review"
                else "Check the format or export a text-readable copy.",
            )
            return
        if d["kind"] == "document" and "text" in f:
            s = f.text.astype("string")
            self.check(
                "Repeated passages",
                s.str.len().gt(32) & s.duplicated(False),
                "The same text appears more than once.",
                "Check for repeated headers or copied passages.",
                "Are these independent accounts or copies of one source?",
            )
            signals = {
                "Commercial": [
                    (
                        "Payment terms to check",
                        r"(?i)\b(?:past due|overdue|unpaid|chargeback|payment failed|disputed|refund pending)\b",
                        "Check settlement status against the latest invoice or payment record.",
                    ),
                    (
                        "Fulfillment terms to check",
                        r"(?i)\b(?:backordered|out of stock|stockout|shipment delayed|late delivery)\b",
                        "Compare available stock and promised delivery dates with the current order.",
                    ),
                ],
                "Maintenance": [
                    (
                        "Service language to check",
                        r"(?i)\b(?:leak|trip|overheat\w*|vibration|shutdown|fault|alarm)\b",
                        "Match the note to an asset and work order before requesting a technical review.",
                    )
                ],
                "Research": [
                    (
                        "Study limitations mentioned",
                        r"(?i)\b(?:excluded|missing data|contaminat\w*|outlier|calibration|lost sample)\b",
                        "Check the protocol, exclusions and raw observations before interpreting the result.",
                    )
                ],
                "General": [
                    (
                        "Open items mentioned",
                        r"(?i)\b(?:unresolved|to do|todo|pending|overdue|not verified|incomplete)\b",
                        "Check the surrounding text for a later update or resolution.",
                    )
                ],
            }
            for title, pattern, action in signals.get(self.mode, []):
                self.check(
                    title,
                    s.str.contains(pattern, na=False),
                    "Keyword match only. The surrounding text may negate or resolve it.",
                    action,
                    columns=["text"],
                )
            if self.mode == "Case review":
                self.case_checks()
                self.check(
                    "Time without date on this line",
                    s.str.contains(CLOCK, na=False) & ~s.str.contains(DATE, na=False),
                    "Another line may supply the date.",
                    "",
                    "Which date and time zone does the document establish?",
                    ["text"],
                )
            return
        try:
            dup = f.duplicated(keep=False)
        except TypeError:
            dup = f.astype("string").duplicated(keep=False)
        self.check(
            "Identical records",
            dup,
            "Counts include all copies. Repeats can inflate totals.",
            "Compare source IDs and quantities before excluding a copy.",
            "Are these separate observations or repeated imports?",
            high=True,
        )
        missing = {}
        any_blank = np.zeros(len(f), dtype=bool)
        for c in f:
            mask = blank(f[c])
            if mask.any():
                missing[c] = int(mask.sum())
                any_blank |= mask.to_numpy(dtype=bool)
        cols = sorted(missing, key=missing.get, reverse=True)[:6]
        self.check(
            "Incomplete records",
            any_blank,
            ", ".join(f"{c} ({missing[c]:,} blank)" for c in cols),
            "Check which fields are optional. Recover required values before calculating totals.",
            "Are these blanks expected, redacted or absent in the original?",
            cols,
        )
        key = self.col("transactionid invoiceid orderid recordid sampleid evidenceid eventid wonumber")
        if key is not None:
            self.check(
                "Repeated identifiers",
                f[key].duplicated(False) & ~blank(f[key]),
                f"{key} occurs on multiple records.",
                "Check for separate line items, revisions or duplicates before aggregating.",
                "Does this ID describe several events or copies of the same event?",
                [key],
            )
        if self.mode == "Case review":
            self.case_checks()
            return
        if self.mode == "Commercial":
            self.commercial()
        if self.mode == "Maintenance":
            eq, reason = self.col("equipment assettag asset machine"), self.col("failuremode fault issue")
            if eq and reason:
                self.check(
                    "Recurring faults",
                    ~blank(f[reason]) & ~blank(f[eq]) & f.duplicated([eq, reason], keep=False),
                    "The same equipment label and fault recur across the file.",
                    "Compare dates in Maintenance and have a technician check repeat work orders.",
                    columns=[eq, reason],
                    high=True,
                )
        for c in f.select_dtypes(include="number"):
            if re.search(r"id$|code$|year|phone|zip|postal|number$", str(c), re.I):
                continue
            s = f[c].astype(float)
            self.check(
                f"Infinite values in {c}",
                s.abs().eq(np.inf),
                "An infinite value can distort summaries.",
                "Check divisions by zero and missing-value codes.",
                columns=[c],
            )
            valid = s[np.isfinite(s)]
            if len(valid) < 10:
                continue
            a, b = valid.quantile([0.25, 0.75])
            if a == b:
                continue
            low, high = a - 1.5 * (b - a), b + 1.5 * (b - a)
            self.check(
                f"Unusual values in {c}",
                np.isfinite(s) & ((s < low) | (s > high)),
                f"Outside {low:,.4g} to {high:,.4g} using the 1.5 × IQR rule.",
                "Check units and calibration against raw observations. Retain legitimate extremes."
                if self.mode == "Research"
                else "Compare similar records and verify units before changing the value.",
                columns=[c],
            )

    def commercial(self):
        f = self.f
        q, p, t = (
            self.col("qty quantity units"),
            self.col("unitprice price"),
            self.col("subtotal linetotal total amount"),
        )
        if None not in (q, p, t):
            amount = numeric(f[q]) * numeric(f[p])
            total = numeric(f[t])
            self.check(
                "Price check unavailable",
                amount.isna() | total.isna(),
                "At least one input is missing or nonnumeric.",
                "Confirm the currency and decimal format before comparing totals.",
                columns=[q, p, t],
            )
            self.check(
                "Line amount differs from expected price",
                (amount - total).abs().gt(0.01000001),
                f"{q} × {p} differs from {t} by more than 0.01.",
                "Reconcile discounts, tax, fees and rounding against the invoice before correcting the amount.",
                columns=[q, p, t],
                high=True,
            )
            if self.flags and self.flags[-1]["title"] == "Line amount differs from expected price":
                i = self.flags[-1]["rows"][0] - 1
                self.flags[-1]["why"] += (
                    f" Row {i + 1} expects {amount.iloc[i]:,.2f} and shows {total.iloc[i]:,.2f} (difference {total.iloc[i] - amount.iloc[i]:+,.2f})."
                )
        stock, limit = (
            self.col("stock inventory onhand stockquantity"),
            self.col("reorderpoint minimumstock minstock"),
        )
        if stock:
            self.check(
                "Stock at or below threshold",
                numeric(f[stock]) <= (numeric(f[limit]) if limit else 0),
                f"{stock} is at or below {limit or 'zero'}.",
                "Check open orders and supplier lead times before replenishing.",
                columns=[stock] + ([limit] if limit else []),
            )
        status = self.col("paymentstatus status")
        if status:
            self.check(
                "Failed or disputed transactions",
                f[status]
                .astype("string")
                .str.strip()
                .str.lower()
                .isin(["failed", "declined", "disputed", "chargeback"]),
                f"{status} records an exception.",
                "Check settlement and retries with the provider before attempting another charge.",
                columns=[status],
                high=True,
            )
        cost, revenue = self.col("cost totalcost"), self.col("revenue sales")
        if cost and revenue:
            self.check(
                "Cost exceeds revenue",
                numeric(f[cost]) > numeric(f[revenue]),
                "Row-level margin is negative.",
                "Check currency, units and period. Review discounts and returns.",
                columns=[cost, revenue],
            )

    def case_checks(self):
        key = self.col("eventid evidenceid")
        when = self.col("timestamp eventtime datetime")
        if key and when:
            known = ~blank(self.f[key]) & ~blank(self.f[when])
            distinct = self.f[when].where(known).groupby(self.f[key]).transform("nunique")
            self.check(
                "Several times for one ID",
                known & distinct.gt(1),
                "A single ID appears with different time values.",
                "",
                "Are these separate events, revisions or different clock settings?",
                [key, when],
                True,
            )
        for k, c in self.keys.items():
            if k in (
                "time",
                "timestamp",
                "eventtime",
                "calltime",
                "datetime",
                "date",
                "eventdate",
                "observedat",
                "when",
            ):
                s = self.f[c].astype("string")
                clock, dated = s.str.contains(CLOCK, na=False), s.str.contains(DATE, na=False)
                self.check(
                    f"Unclear timing in {c}",
                    ~blank(s) & ((~clock & ~dated) | s.str.contains(QUALIFIER, na=False)),
                    "Approximate wording or unrecognized format.",
                    "",
                    "What precision does the original log support?",
                    [c],
                    True,
                )
                if "date" not in self.keys and "eventdate" not in self.keys:
                    self.check(
                        f"Clock readings without dates in {c}",
                        clock & ~dated,
                        "These records alone cannot establish the day.",
                        "",
                        "Is a date recorded in a header or device log?",
                        [c],
                    )
            if k in ("description", "notes", "statement", "whathappened", "tip", "text", "details"):
                self.check(
                    f"Uncertain language in {c}",
                    self.f[c].astype("string").str.contains(QUALIFIER, na=False),
                    "The wording includes a qualifier.",
                    "",
                    "Which details are firsthand observations?",
                    [c],
                )


def run_review(data, mode):
    start = time.perf_counter()
    flags, inventory = [], []
    for name, d in data.items():
        if d["kind"] == "entities":
            continue
        r = Review(name, d, mode)
        try:
            r.inspect(d)
        except (TypeError, ValueError, KeyError, OverflowError) as e:
            r.flag(
                "Incomplete check",
                type(e).__name__,
                "Is the source readable?"
                if mode == "Case review"
                else "Check column types and export again.",
            )
        flags.extend(r.flags)
        inventory.append(
            dict(
                dataset=name,
                source=d["source"],
                kind=d["kind"],
                records=len(r.f),
                fields=list(map(str, r.f.columns)),
                checks=r.checks,
                flags=len(r.flags),
            )
        )
    flags.extend(reconcile(data, mode))
    for item in inventory:
        item["flags"] = sum(x["dataset"] == item["dataset"] for x in flags)
    flags.sort(key=lambda item: item["priority"] != "Review")
    return dict(mode=mode, inventory=inventory, flags=flags, seconds=time.perf_counter() - start)


def evidence(data, flag):
    f = data[flag["dataset"]]["frame"]
    first = [c for c in f if str(c) in flag["columns"]]
    records = f.iloc[[i - 1 for i in flag["rows"]]][first + [c for c in f if c not in first]].copy()
    records.index = pd.Index(flag["rows"], name="Imported row")
    return records


def reconcile(data, mode):
    """Only compare exact, named keys across comparable tables. Never join people's names."""
    if mode not in ("Commercial", "Research", "Case review"):
        return []
    groups, results = {}, []
    keys = {
        "Commercial": ["orderid", "invoiceid", "transactionid"],
        "Research": ["sampleid"],
        "Case review": ["evidenceid", "eventid"],
    }[mode]
    for name, d in data.items():
        if d.get("parent") or d["kind"] != "table" or d["frame"].empty:
            continue
        r = Review(name, d, mode)
        for key in keys:
            if key in r.keys:
                groups.setdefault(key, []).append(r)
    for key, tables in groups.items():
        if len(tables) != 2:
            continue
        for a, b in (tables, tables[::-1]):
            c, other = a.keys[key], b.keys[key]
            ids = a.f[c].astype("string").str.strip()
            a.check(
                f"{c} absent from {b.name}",
                ~blank(ids) & ~ids.isin(b.f[other].astype("string").str.strip()),
                "Exact ID comparison across two files. They may cover different periods.",
                "Compare coverage and ID formats, then reconcile unmatched entries with the original export.",
                "Do both sources use the same ID convention and cover the same period?",
                [c],
            )
            results.extend(a.flags)
            a.flags.clear()
    return results


def page_rows(flag, page):
    if "_bitmap" not in flag:
        return flag["rows"]
    packed = np.frombuffer(base64.b64decode(flag["_bitmap"]), dtype=np.uint8)
    return (np.flatnonzero(np.unpackbits(packed))[12 * (page - 1) : 12 * page] + 1).tolist()


def summary(report, notes):
    out = [
        "NYAME   /   " + report["mode"].upper(),
        "",
        "Imported records only. Flag counts may overlap. Verify each finding against its source.",
        "",
        "FILES",
    ]
    for item in report["inventory"]:
        out.append(
            f"{item['source']} · {item['dataset']} · Records: {item['records']:,} · Flags: {item['flags']}"
        )
    case = report["mode"] == "Case review"
    out.extend(["", "EVIDENCE GAPS" if case else "RED FLAGS"])
    if not report["flags"]:
        out.append("No issues detected by applicable rules. Accuracy has not been verified.")
    for i, x in enumerate(report["flags"]):
        note = notes.get(i, {})
        out.extend(
            [
                "",
                f"{i + 1}. {x['title']}   [{note.get('status', 'Open')}]",
                f"{x['dataset']} · Affected records: {x['count']:,} · First row references: "
                + ", ".join(map(str, x["rows"])),
                x["why"],
                ("Question: " if case else "Next step: ") + x["follow"],
            ]
        )
        if note.get("note"):
            out.append("Reviewer: " + note["note"])
    return "\n".join(out)
