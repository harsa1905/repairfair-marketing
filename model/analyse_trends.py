"""Summarise the hand-downloaded Google Trends CSVs in research/gtm/manual/trends/.

Google Trends values are relative (0 to 100 within each download), so only shapes and
ratios inside one file are compared, never levels across files.
Prints: month-of-year index for each solo series (100 = that series' average week),
change between the first and last 52 weeks, and the shares inside the comparison files.
Run: python model/analyse_trends.py
"""
import csv
import statistics as st
from collections import defaultdict
from pathlib import Path

T = Path(__file__).resolve().parents[1] / "research" / "gtm" / "manual" / "trends"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def load(path):
    rows = list(csv.reader(open(path, encoding="utf-8-sig")))
    head = next(i for i, r in enumerate(rows) if r and r[0] == "Week")
    cols = rows[head][1:]
    data = []
    for r in rows[head + 1:]:
        if len(r) == len(cols) + 1:
            data.append((r[0], [float(x.replace("<1", "0.5")) for x in r[1:]]))
    return cols, data


def season(path):
    cols, data = load(path)
    out = {}
    for j, c in enumerate(cols):
        vals = [v[j] for _, v in data]
        mean = st.mean(vals) or 1
        by = defaultdict(list)
        for w, v in data:
            by[int(w[5:7])].append(v[j])
        idx = [round(100 * st.mean(by[m]) / mean) for m in range(1, 13)]
        first, last = st.mean(vals[:52]), st.mean(vals[-52:])
        out[c] = (idx, round(100 * (last / first - 1)) if first else None)
    return out


print("Month-of-year index, Australia (100 = average week)")
print(f"{'series':18}" + "".join(f"{m:>5}" for m in MONTHS) + "   5y change")
for f in sorted((T / "solo").glob("solo_*_AU.csv")):
    for c, (idx, ch) in season(f).items():
        print(f"{c:18}" + "".join(f"{x:5}" for x in idx) + f"   {ch:+}%")

for name in ["driver_pain_AU-NSW.csv", "workshop_software_AU-NSW.csv", "driver_demand_AU-NSW.csv", "region_AU-NSW.csv"]:
    cols, data = load(T / name)
    means = [st.mean(v[j] for _, v in data) for j in range(len(cols))]
    print(f"\n{name}: mean over 5 years, relative within this file")
    for c, m in zip(cols, means):
        print(f"  {c:24} {m:6.2f}")


# ---------------------------------------------------------------- CSVs for Power BI
PB = Path(__file__).resolve().parents[1] / "powerbi" / "data"

with open(PB / "trends_season.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["series", "month_num", "month", "search_index"])
    for name in ["car_service", "mechanic", "rego_check", "tyres"]:  # logbook left out: too few searches to read
        for c, (idx, _) in season(T / "solo" / f"solo_{name}_AU.csv").items():
            for m, v in enumerate(idx, 1):
                w.writerow([c, m, MONTHS[m - 1], v])

with open(PB / "trends_related.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["query", "score", "rank"])
    rows = [r for r in csv.DictReader(open(T / "related_mechanic_AU.csv", encoding="utf-8-sig")) if r["relation"] == "top"]
    for i, r in enumerate(rows[:12], 1):
        w.writerow([r["query"], int(r["value"]), i])

with open(PB / "trends_compare.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["comparison", "term", "share", "sort"])
    for comp, name, keep in [("drivers", "driver_pain_AU-NSW.csv", None),
                             # Protractor left out: its searches are mostly the geometry tool
                             ("owners", "workshop_software_AU-NSW.csv", ["mechanic", "MechanicDesk", "Workshop Software", "workshop software"])]:
        cols, data = load(T / name)
        means = {c: st.mean(v[j] for _, v in data) for j, c in enumerate(cols) if keep is None or c in keep}
        tot = sum(means.values())
        for i, (c, m) in enumerate(sorted(means.items(), key=lambda kv: -kv[1]), 1):
            label = {"Workshop Software": "Workshop Software (the product)",
                     "workshop software": "workshop software (any)"}.get(c, c)  # Power BI ignores case in text
            w.writerow([comp, label, round(m / tot, 5), i])
print("\nwrote powerbi/data/trends_season.csv, trends_related.csv, trends_compare.csv")
