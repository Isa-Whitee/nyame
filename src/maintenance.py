"""
Maintenance intelligence: read work orders, alarm logs, asset registers and inspection notes, and say
which equipment needs attention and why.

The same equipment is written many ways ("P-101A", "Pump 101 A", "PMP-0101-A", "P101A_VIB_HI"), so every
reference goes through fuzzy matching first. Then, per asset:

- corrective vs preventive work, downtime and cost;
- MTBF (mean time between failures) and MTTR (mean time to repair);
- repeat failures: the same failure on the same asset within 30 days of the last fix, the sign that a
  repair treated the symptom and not the cause;
- trend: failures in the latest 90 days against the 90 before;
- alarms and what inspection notes say (vibration, temperature, leaks...);
- a 0-100 risk score that weighs all of it by how critical the asset is.

Every finding is written as a plain sentence with the numbers behind it.
"""
import re
from collections import Counter, defaultdict

import pandas as pd

from fuzzy import canonical_tag, find_tags, match_references, match_report

REPEAT_DAYS = 30
CORRECTIVE_WORDS = ("corr", "break", "fail", "repair", "emerg", "reactive", "fault", "unplanned")
PREVENTIVE_WORDS = ("prev", "pm", "planned", "routine", "inspect", "schedul", "condition", "predict")
SIGNALS = {
    "vibration": r"vibrat|\bvib\b|_vib",
    "temperature": r"temp|overheat|hot\b|running hot|thermal",
    "leak": r"leak|drip|seep",
    "noise": r"noise|noisy|grind|squeal",
    "trip": r"\btrip|tripped",
    "corrosion": r"corro|rust",
    "wear": r"wear|worn",
}
CRITICALITY = {"a": 1.0, "high": 1.0, "1": 1.0, "critical": 1.0, "b": 0.7, "medium": 0.7, "2": 0.7,
               "c": 0.45, "low": 0.45, "3": 0.45}


def find_column(frame, *words, exclude=()):
    for word in words:
        for c in frame.columns:
            name = str(c).lower()
            if word in name and not any(x in name for x in exclude):
                return c
    return None


def is_maintenance(datasets):
    """True when one of the tables looks like work orders: an equipment column and a date."""
    return find_work_orders(datasets) is not None


def find_work_orders(datasets):
    best, best_score = None, 0
    for name, d in datasets.items():
        frame = d["frame"]
        if d["kind"] != "table" or frame.empty:
            continue
        asset = find_column(frame, "equipment", "asset", "tag", "unit", "machine")
        date = next((c for c in frame.columns if pd.api.types.is_datetime64_any_dtype(frame[c])), None)
        if asset is None or date is None:
            continue
        score = sum(1 for w in ("work", "type", "failure", "fault", "downtime", "cost", "priority", "wo")
                    if any(w in str(c).lower() for c in frame.columns))
        if score > best_score:
            best, best_score = name, score
    return best if best_score >= 2 else None


def kind_of_work(value):
    text = str(value).lower()
    if any(w in text for w in CORRECTIVE_WORDS):
        return "corrective"
    if any(w in text for w in PREVENTIVE_WORDS):
        return "preventive"
    return "other"


def analyze(datasets):
    """Everything the Maintenance page shows. None when there are no work orders to read."""
    wo_name = find_work_orders(datasets)
    if wo_name is None:
        return None
    wo = datasets[wo_name]["frame"].copy()
    asset_col = find_column(wo, "equipment", "asset", "tag", "unit", "machine")
    date_col = find_column(wo, "raised", "opened", "reported", "created", "start", "date")
    if date_col is None or not pd.api.types.is_datetime64_any_dtype(wo[date_col]):
        date_col = next(c for c in wo.columns if pd.api.types.is_datetime64_any_dtype(wo[c]))
    done_col = find_column(wo, "complet", "closed", "finish", "end")
    if done_col is not None and not pd.api.types.is_datetime64_any_dtype(wo[done_col]):
        done_col = None
    type_col = find_column(wo, "work type", "type", "class", "category")
    mode_col = find_column(wo, "failure", "mode", "cause", "fault", "problem")
    down_col = find_column(wo, "downtime", "outage", "hours down")
    cost_col = find_column(wo, "cost", "amount", "spend")
    text_col = find_column(wo, "description", "notes", "comment", "summary", "details")

    # 1. One name per asset, whatever way it was written
    references = list(wo[asset_col].dropna().astype(str))
    register = find_register(datasets)
    alarms = find_alarms(datasets)
    if register is not None:
        references += list(register[0][register[1]].dropna().astype(str))
    if alarms is not None:
        references += list(alarms[0][alarms[1]].dropna().astype(str))
    mapping, method = match_references(references)
    wo["asset"] = wo[asset_col].astype(str).str.strip().map(mapping)   # pandas maps each distinct value once
    wo = wo[wo["asset"].notna() & (wo["asset"] != "nan")]
    wo["when"] = wo[date_col]
    wo["work"] = wo[type_col].map(kind_of_work) if type_col else "other"
    if mode_col is not None:
        wo["mode"] = wo[mode_col].fillna("").astype(str).str.strip().str.lower()
    else:
        wo["mode"] = ""
    wo["downtime"] = pd.to_numeric(wo[down_col], errors="coerce").fillna(0) if down_col else 0.0
    wo["cost"] = pd.to_numeric(wo[cost_col], errors="coerce").fillna(0) if cost_col else 0.0
    if done_col is not None:
        wo["repair_h"] = (wo[done_col] - wo[date_col]).dt.total_seconds() / 3600
    else:
        wo["repair_h"] = wo["downtime"].where(wo["downtime"] > 0)
    wo = wo.sort_values("when")
    corrective = wo[wo["work"] == "corrective"]
    end = wo["when"].max()
    span_days = max(1.0, (end - wo["when"].min()).total_seconds() / 86400)

    # 2. Repeat failures: same asset, same failure, within REPEAT_DAYS of the previous one (vectorised:
    #    sort, then compare each failure with the one before it in its asset-and-mode group)
    failures = corrective.assign(key=corrective["mode"].where(corrective["mode"] != "", "failure"))
    failures = failures.sort_values(["asset", "key", "when"])
    previous = failures.groupby(["asset", "key"])["when"].shift()
    gap = (failures["when"] - previous).dt.days
    hit = failures[gap.notna() & (gap <= REPEAT_DAYS)]
    repeats = pd.DataFrame({"asset": hit["asset"], "failure": hit["key"], "previous fix": previous[hit.index].dt.date,
                            "failed again": hit["when"].dt.date, "days later": gap[hit.index].astype(int)}
                           ).sort_values("failed again").reset_index(drop=True)

    # 3. Signals: alarms and words in notes, per asset
    alarm_counts, alarm_recent = Counter(), Counter()
    if alarms is not None:
        frame, tag_col, time_col = alarms
        for tag, at in zip(frame[tag_col].astype(str), frame[time_col] if time_col else [None] * len(frame)):
            asset = mapping.get(tag.strip()) or canonical_tag(tag)
            if asset:
                alarm_counts[asset] += 1
                if at is not None and pd.notna(at) and (end - at).days <= 90:
                    alarm_recent[asset] += 1
    signal_counts = defaultdict(Counter)
    # (asset or None, text) -> how many times; each distinct text is read once, however often it repeats
    texts = Counter()
    for name, d in datasets.items():
        if d["kind"] == "document":
            texts.update((None, str(t)) for t in d["frame"].get("text", []))
    if text_col is not None:
        texts.update(corrective.groupby(["asset", text_col]).size().to_dict())
    for (asset, text), count in texts.items():
        tags = [asset] if asset else find_tags(text)
        found = [signal for signal, pattern in SIGNALS.items() if re.search(pattern, text, re.IGNORECASE)]
        for tag in tags:
            for signal in found:
                signal_counts[tag][signal] += count

    # 4. Per asset
    crit = {}
    desc = {}
    if register is not None:
        reg, tag_col = register
        crit_col = find_column(reg, "critical", "priority", "class")
        desc_col = find_column(reg, "description", "name", "desc")
        for _, row in reg.iterrows():
            asset = mapping.get(str(row[tag_col]).strip()) or canonical_tag(row[tag_col])
            if asset:
                crit[asset] = CRITICALITY.get(str(row[crit_col]).strip().lower(), 0.7) if crit_col else 0.7
                desc[asset] = str(row[desc_col]) if desc_col else ""
    rows = []
    for asset, group in wo.groupby("asset"):
        fails = group[group["work"] == "corrective"]
        times = fails["when"].tolist()
        gaps = [(b - a).total_seconds() / 86400 for a, b in zip(times, times[1:])]
        recent = (fails["when"] > end - pd.Timedelta(days=90)).sum()
        before = ((fails["when"] <= end - pd.Timedelta(days=90)) & (fails["when"] > end - pd.Timedelta(days=180))).sum()
        modes = Counter(m for m in fails["mode"] if m)
        rows.append({
            "asset": asset, "description": desc.get(asset, ""),
            "criticality": {1.0: "A", 0.7: "B", 0.45: "C"}.get(crit.get(asset), "?"),
            "work orders": len(group), "failures": len(fails), "preventive": int((group["work"] == "preventive").sum()),
            "repeat failures": int((repeats["asset"] == asset).sum()) if len(repeats) else 0,
            "failures last 90d": int(recent), "failures 90d before": int(before),
            "MTBF (days)": round(sum(gaps) / len(gaps), 1) if gaps else None,
            "MTTR (h)": round(fails["repair_h"].mean(), 1) if fails["repair_h"].notna().any() else None,
            "downtime (h)": round(group["downtime"].sum(), 1), "cost": round(group["cost"].sum(), 2),
            "top failure": modes.most_common(1)[0][0] if modes else "",
            "alarms": alarm_counts[asset], "alarms last 90d": alarm_recent[asset],
            "signals": ", ".join(f"{k} ×{v}" for k, v in signal_counts[asset].most_common(3)),
        })
    assets = pd.DataFrame(rows)
    if assets.empty:
        return None

    # 5. Risk: how often it fails, how often fixes don't hold, how much it costs to be down, whether it's
    #    getting worse and whether the sensors agree, weighted by how much the site depends on it.
    def scaled(col):
        top = assets[col].max()
        return assets[col] / top if top else 0
    trend = ((assets["failures last 90d"] - assets["failures 90d before"]).clip(lower=0) /
             assets["failures last 90d"].clip(lower=1))
    weight = assets["asset"].map(lambda a: crit.get(a, 0.7))
    assets["risk"] = (100 * weight * (0.28 * scaled("failures") + 0.24 * scaled("repeat failures")
                                      + 0.18 * scaled("downtime (h)") + 0.15 * trend
                                      + 0.15 * scaled("alarms last 90d"))).round(0).astype(int)
    assets = assets.sort_values(["risk", "failures"], ascending=False).reset_index(drop=True)

    # 6. Month by month, and failure modes
    monthly = (wo.assign(month=wo["when"].dt.to_period("M").dt.to_timestamp())
               .pivot_table(index="month", columns="work", values="asset", aggfunc="count", fill_value=0)
               .reset_index())
    modes = (corrective[corrective["mode"] != ""].groupby("mode")
             .agg(failures=("asset", "size"), assets=("asset", "nunique"), downtime=("downtime", "sum"))
             .sort_values("failures", ascending=False).reset_index())

    matched = match_report(references)
    findings = write_findings(assets, repeats, corrective, span_days, matched, signal_counts)
    return {"work_orders": wo_name, "assets": assets, "repeats": repeats, "monthly": monthly, "modes": modes,
            "matched": matched, "findings": findings, "rows": len(wo), "span_days": span_days,
            "subject": assets.iloc[0]["asset"], "spellings": len(set(references))}


def find_register(datasets):
    for name, d in datasets.items():
        frame = d["frame"]
        if d["kind"] != "table" or frame.empty:
            continue
        tag_col = find_column(frame, "asset tag", "tag", "asset", "equipment")
        if tag_col and find_column(frame, "critical", "install", "description") and frame[tag_col].is_unique:
            return frame, tag_col
    return None


def find_alarms(datasets):
    for name, d in datasets.items():
        frame = d["frame"]
        if d["kind"] != "table" or frame.empty:
            continue
        tag_col = find_column(frame, "tag", "point", "signal", "source")
        alarmish = find_column(frame, "alarm", "message", "event", "condition")
        time_col = next((c for c in frame.columns if pd.api.types.is_datetime64_any_dtype(frame[c])), None)
        if tag_col and alarmish and time_col and frame[tag_col].astype(str).map(canonical_tag).notna().mean() > 0.5:
            return frame, tag_col, time_col
    return None


def write_findings(assets, repeats, corrective, span_days, matched, signal_counts):
    out = []
    months = span_days / 30.4
    top = assets.iloc[0]
    if top["failures"]:
        line = (f"{top['asset']}{' (' + top['description'] + ')' if top['description'] else ''} is the biggest risk "
                f"(score {top['risk']}): {top['failures']} failures in {months:.0f} months, "
                f"{top['downtime (h)']:.0f} hours down")
        if top["repeat failures"]:
            line += f", and {top['repeat failures']} failed again within {REPEAT_DAYS} days of being fixed"
        out.append(line + ".")
        if top["top failure"]:
            share = (corrective[corrective["asset"] == top["asset"]]["mode"] == top["top failure"]).mean()
            out.append(f"{share:.0%} of {top['asset']}'s failures are \"{top['top failure']}\". The same failure coming back "
                       "points to a root cause the repairs aren't reaching.")
        if signal_counts[top["asset"]]:
            out.append(f"Inspection notes and work orders for {top['asset']} mention "
                       + ", ".join(f"{k} {v} times" for k, v in signal_counts[top["asset"]].most_common(3)) + ".")
    for _, row in assets.iloc[1:4].iterrows():
        if row["repeat failures"] >= 3 and row["repeat failures"] >= 0.25 * row["failures"]:
            out.append(f"{row['asset']} keeps coming back: {row['repeat failures']} of its {row['failures']} failures "
                       f"happened within {REPEAT_DAYS} days of the last fix"
                       + (f", mostly \"{row['top failure']}\"" if row["top failure"] else "") + ".")
    worse = assets[(assets["failures last 90d"] > assets["failures 90d before"]) & (assets["failures last 90d"] >= 2)]
    for _, row in worse.head(3).iterrows():
        if row["asset"] != top["asset"]:
            out.append(f"{row['asset']} is getting worse: {row['failures last 90d']} failures in the latest 90 days, "
                       f"against {row['failures 90d before']} in the 90 before.")
    cheap = assets[(assets["failures"] >= 6) & (assets["MTTR (h)"].fillna(99) < 3)]
    for _, row in cheap.head(1).iterrows():
        out.append(f"{row['asset']} fails often ({row['failures']} times) but is quick to fix "
                   f"(MTTR {row['MTTR (h)']} h): a nuisance more than a risk, though the cause is worth a look.")
    pm = assets[(assets["failures"] >= 3) & (assets["preventive"] == 0)]
    for _, row in pm.head(2).iterrows():
        out.append(f"{row['asset']} has failed {row['failures']} times with no preventive maintenance on record.")
    if matched:
        merged = sum(r["ways written"] for r in matched)
        out.append(f"Fuzzy matching joined {merged} different spellings into {len(matched)} assets "
                   f"(for example: {matched[0]['spellings'][:90]}).")
    return out
