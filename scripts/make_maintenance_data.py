"""
Writes the synthetic maintenance practice files to data/raw/maintenance_MOCK-M01/.

Everything is invented: a fictional water treatment works, made-up equipment, made-up technicians.
The files are deliberately messy in the ways real maintenance data is: the same pump is written five
different ways across work orders, alarm logs and inspection notes, and some fields are blank.

Hidden in the noise, three stories for the analysis to find:
- Raw water pump P-101A keeps failing on its drive-end bearing after a seal replacement (repeat failures,
  rising vibration alarms).
- Air compressor C-2 trips on high temperature, more often each month.
- Blower F-12B eats belts, but it's cheap and quick to fix (frequent, low impact).

Run:  python3 scripts/make_maintenance_data.py
"""
import csv
import os
import random
from datetime import datetime, timedelta

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw", "maintenance_MOCK-M01")
rng = random.Random(1017)
START, END = datetime(2025, 1, 6), datetime(2026, 11, 27)

ASSETS = [
    # tag, description, area, installed, criticality, ways it gets written
    ("P-101A", "Raw water intake pump A", "Intake", 2009, "A", ["P-101A", "Pump 101A", "PMP-0101-A", "pump no. 101 a", "P101A", "raw water pump 101A"]),
    ("P-101B", "Raw water intake pump B", "Intake", 2009, "A", ["P-101B", "Pump 101B", "PMP-0101-B", "P101B"]),
    ("P-102", "Backwash pump", "Filters", 2014, "B", ["P-102", "Pump 102", "PMP-0102"]),
    ("P-201A", "Treated water pump A", "Pumping station", 2017, "A", ["P-201A", "Pump 201A", "P201A"]),
    ("P-201B", "Treated water pump B", "Pumping station", 2017, "A", ["P-201B", "Pump 201 B", "P201B"]),
    ("C-1", "Filter air compressor 1", "Filters", 2012, "B", ["C-1", "Compressor 1", "COMP-01"]),
    ("C-2", "Filter air compressor 2", "Filters", 2012, "B", ["C-2", "Compressor 2", "COMP-02", "compressor #2"]),
    ("F-12B", "Aeration blower B", "Aeration", 2019, "C", ["F-12B", "Fan 12B", "blower 12B", "FAN-012-B"]),
    ("M-7", "Clarifier drive motor", "Clarifiers", 2006, "B", ["M-7", "Motor 7", "MTR-07"]),
    ("CV-3", "Sludge conveyor", "Sludge", 2015, "C", ["CV-3", "Conveyor 3", "CONV-03"]),
    ("FL-1", "Rapid gravity filter 1", "Filters", 2010, "B", ["FL-1", "Filter 1", "FLT-01"]),
    ("FL-2", "Rapid gravity filter 2", "Filters", 2010, "B", ["FL-2", "Filter 2", "FLT-02"]),
    ("AG-2", "Flash mixer", "Coagulation", 2016, "C", ["AG-2", "Mixer 2", "AGIT-02"]),
    ("E-4", "Sludge heat exchanger", "Sludge", 2011, "C", ["E-4", "HX-04", "Heat exchanger 4"]),
    ("G-1", "Standby generator", "Power", 2008, "A", ["G-1", "Generator 1", "GEN-01"]),
    ("TR-1", "Site transformer", "Power", 2005, "A", ["TR-1", "Transformer 1", "XFMR-01"]),
    ("T-5", "Chemical dosing tank", "Chemicals", 2013, "C", ["T-5", "Tank 5", "TK-05"]),
    ("V-14", "Inlet isolation valve", "Intake", 2009, "B", ["V-14", "Valve 14", "VLV-014"]),
]
TECHS = ["T. Okafor", "J. Reyes", "S. Lindqvist", "R. Haddad", "M. Novak", "K. Byrne"]
MODES = {
    "P": ["bearing failure", "seal leak", "impeller wear", "coupling misalignment", "motor overload trip"],
    "C": ["high temperature trip", "air leak", "valve failure", "oil carry-over"],
    "F": ["belt failure", "bearing failure", "vibration"],
    "M": ["overheating", "bearing failure", "insulation fault"],
    "CV": ["belt tracking", "roller seized", "motor overload trip"],
    "FL": ["media loss", "valve failure", "air scour fault"],
    "AG": ["gearbox oil leak", "shaft vibration"],
    "E": ["fouling", "gasket leak"],
    "G": ["failed to start", "battery fault", "fuel leak"],
    "TR": ["oil leak", "high temperature"],
    "T": ["level sensor fault", "corrosion"],
    "V": ["actuator fault", "seat leak"],
}


def code(tag):
    return tag.split("-")[0]


def when(day):
    return day.replace(hour=rng.randint(6, 18), minute=rng.choice([0, 10, 15, 20, 30, 40, 45, 50]))


def main():
    os.makedirs(OUT, exist_ok=True)
    orders, notes, alarms = [], [], []
    number = 24000

    def order(tag, kind, opened, mode, text, hours, cost, priority):
        nonlocal number
        number += rng.randint(1, 6)
        spelled = rng.choice(next(a[5] for a in ASSETS if a[0] == tag))
        closed = opened + timedelta(hours=hours + rng.uniform(0.5, 6))
        orders.append({
            "WO Number": f"WO-{number}", "Date Raised": opened.strftime("%d/%m/%Y %H:%M"),
            "Completed": closed.strftime("%d/%m/%Y %H:%M") if closed < END else "",
            "Equipment": spelled, "Work Type": kind, "Priority": priority,
            "Failure Mode": mode if kind == "Corrective" else "",
            "Description": text.format(asset=spelled), "Technician": rng.choice(TECHS),
            "Downtime (h)": round(hours, 1) if kind == "Corrective" else 0, "Cost (GBP)": round(cost, 2)})

    # preventive maintenance on everything, roughly monthly or quarterly
    for tag, desc, area, year, crit, _ in ASSETS:
        every = 30 if crit == "A" else 91
        day = START + timedelta(days=rng.randint(0, every))
        while day < END:
            order(tag, "Preventive", when(day), "", "Routine PM on {asset}: inspect, lubricate, test run. OK.",
                  0, rng.uniform(90, 260), "Low")
            if rng.random() < 0.18:
                order(tag, "Inspection", when(day + timedelta(days=3)), "",
                      "Condition inspection of {asset}. Readings logged.", 0, rng.uniform(60, 120), "Low")
            day += timedelta(days=every + rng.randint(-4, 6))

    # background corrective work: everything breaks now and then
    for tag, desc, area, year, crit, _ in ASSETS:
        for _ in range(rng.randint(1, 4)):
            day = START + timedelta(days=rng.randint(0, (END - START).days - 1))
            mode = rng.choice(MODES[code(tag)])
            order(tag, "Corrective", when(day), mode, "{asset} " + mode + ". Repaired and returned to service.",
                  rng.uniform(1.5, 10), rng.uniform(300, 2400), rng.choice(["Medium", "High"]))

    # Story 1: P-101A. A seal is replaced in September 2025, then the drive-end bearing keeps failing.
    order("P-101A", "Corrective", when(datetime(2025, 9, 2)), "seal leak",
          "{asset} mechanical seal leaking at gland. Seal replaced with non-OEM part (OEM on back order).", 9.5, 3150, "High")
    bearing_days = [datetime(2025, 10, 21), datetime(2025, 11, 30), datetime(2026, 1, 14), datetime(2026, 2, 9),
                    datetime(2026, 4, 2), datetime(2026, 4, 29), datetime(2026, 7, 6), datetime(2026, 8, 1),
                    datetime(2026, 9, 24), datetime(2026, 10, 19)]
    for day in bearing_days:
        order("P-101A", "Corrective", when(day), "bearing failure",
              "{asset} drive-end bearing failed, high vibration and noise. Bearing replaced, alignment checked.",
              rng.uniform(10, 18), rng.uniform(2600, 4800), "Emergency")
    # Story 2: C-2 trips on temperature, more often each month in 2026.
    for month in range(1, 12):
        for _ in range(month // 3):
            day = datetime(2026, month, rng.randint(1, 27))
            order("C-2", "Corrective", when(day), "high temperature trip",
                  "{asset} tripped on high discharge temperature. Reset, cooler fins cleaned.", rng.uniform(1, 3),
                  rng.uniform(150, 400), "High")
    # Story 3: F-12B goes through belts: often, but cheap and quick.
    day = START
    while day < END:
        day += timedelta(days=rng.randint(28, 50))
        order("F-12B", "Corrective", when(day), "belt failure", "{asset} drive belt snapped. Belt replaced.",
              rng.uniform(0.5, 1.5), rng.uniform(60, 140), "Medium")

    # Alarm log, written the way the control system writes tags: P101A_VIB_HI
    def alarm(tag, at, name, value, unit):
        alarms.append({"Timestamp": at.strftime("%Y-%m-%d %H:%M:%S"), "Tag": tag.replace("-", "") + "_" + name,
                       "Message": {"VIB_HI": "Vibration high", "TEMP_HI": "Temperature high", "TRIP": "Unit tripped",
                                   "PRESS_LO": "Pressure low"}[name], "Value": value, "Unit": unit})
    day = START
    while day < END:
        months_after_seal = max(0, (day - datetime(2025, 9, 2)).days / 30)
        if rng.random() < 0.05 + 0.04 * months_after_seal:
            alarm("P-101A", when(day), "VIB_HI", round(4.5 + 0.35 * months_after_seal + rng.uniform(0, 1.5), 1), "mm/s")
        if day.year == 2026 and rng.random() < 0.04 * day.month:
            alarm("C-2", when(day), "TEMP_HI", round(rng.uniform(104, 118), 1), "degC")
        if rng.random() < 0.03:
            tag = rng.choice([a[0] for a in ASSETS])
            alarm(tag, when(day), rng.choice(["PRESS_LO", "TEMP_HI"]), round(rng.uniform(1, 100), 1), "")
        day += timedelta(days=1)

    # Inspection notes: free text, the way engineers write
    readings = [(datetime(2025, 8, 12), 2.9), (datetime(2025, 10, 9), 4.2), (datetime(2026, 1, 6), 5.6),
                (datetime(2026, 3, 4), 7.1), (datetime(2026, 6, 15), 7.8), (datetime(2026, 9, 9), 8.6)]
    for day, value in readings:
        notes.append(f"{day:%d %b %Y} - Pump 101 A: vibration {value} mm/s at DE bearing. "
                     + ("Within limits." if value < 4.5 else "Above alert level (4.5 mm/s). Recommend root cause analysis, check seal and alignment."))
    notes += [
        "14 Mar 2026 - compressor #2 running hot, discharge 109 degC. Cooler partly blocked with dust.",
        "02 Jun 2026 - COMP-02 tripped twice during filter backwash. Ambient temperature high in compressor house.",
        "21 Jul 2026 - Blower 12B belt worn again, replaced. Pulley alignment looks off.",
        "05 Aug 2026 - P-101B running normally, vibration 2.4 mm/s. Duty switched to B while A is repaired.",
        "30 Sep 2026 - Raw water pump 101A: bearing replaced for the 9th time since the seal change. "
        "Engineering asks: was the non-OEM seal fitted with the wrong shaft sleeve? Recommend full RCA.",
        "11 Oct 2026 - Generator 1 load test passed. Battery voltage OK.",
    ]

    with open(os.path.join(OUT, "work_orders.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(orders[0]))
        w.writeheader()
        ordered = sorted(orders, key=lambda o: datetime.strptime(o["Date Raised"], "%d/%m/%Y %H:%M"))
        for i, o in enumerate(ordered):          # numbers go up with time, as in a real system
            o["WO Number"] = f"WO-{24000 + i * 3 + rng.randint(0, 2)}"
        w.writerows(ordered)
    with open(os.path.join(OUT, "alarm_log.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(alarms[0]))
        w.writeheader()
        w.writerows(sorted(alarms, key=lambda a: a["Timestamp"]))
    with open(os.path.join(OUT, "asset_register.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Asset Tag", "Description", "Area", "Year Installed", "Criticality"])
        for tag, desc, area, year, crit, _ in ASSETS:
            w.writerow([tag, desc, area, year, crit])
    with open(os.path.join(OUT, "inspection_notes.txt"), "w") as f:
        f.write("[FICTIONAL PRACTICE DATA - NOT A REAL SITE]\nHarlow Water Treatment Works (fictional) - inspection notes\n\n")
        f.write("\n".join(sorted(notes, key=lambda n: datetime.strptime(n[:11], "%d %b %Y"))) + "\n")
    with open(os.path.join(OUT, "README.txt"), "w") as f:
        f.write("FICTIONAL PRACTICE DATA - NOT A REAL SITE\n\nSynthetic maintenance records for Harlow Water Treatment "
                "Works (fictional), made by scripts/make_maintenance_data.py.\nEquipment is written several ways on "
                "purpose, to test fuzzy matching. Every name, tag and number is invented.\n")
    print(f"{len(orders)} work orders, {len(alarms)} alarms, {len(notes)} notes -> {OUT}")


if __name__ == "__main__":
    main()
