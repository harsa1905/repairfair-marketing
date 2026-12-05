"""Where to start: score the six Sydney regions for a first round of workshop visits.

Reads data/review_model.json (aggregates only) and writes:
  data/region_score.json        scores, ranks and the weight sensitivity check
  powerbi/data/region_score.csv one row per region, for the Power BI page

Four criteria, each scaled 0 to 1 across the six regions (1 = better place to start):
  pain        share of negative reviews coded A or D (bill above quote, no approval, or work not needed).
              Uses the LOW end of each region's 95% range, so a small region is not favoured just
              because its estimate is noisy.
  crowding    light vehicles per listed workshop, reversed: fewer cars per workshop means more
              workshops competing for each driver, so reputation matters more.
  targets     number of independent workshops listed (more shops to visit).
  walkable    median number of other workshops within 2 km (more visits per trip).

Pairs: a starting patch of two regions only counts if their centres (mean of listing
coordinates) are within NEARBY_KM of each other.

Default weights are a judgement call, so the script also tries every weighting on a 0.1 grid
(286 combinations, each criterion between 0 and 1, summing to 1) and reports how often each
region lands in the top two. That shows whether the choice depends on the weights.

This is a planning aid, not a forecast. Run: python model/region_score.py
"""
import csv
import itertools
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
m = json.load(open(ROOT / "data" / "review_model.json", encoding="utf-8"))

WEIGHTS = {"pain": 0.35, "crowding": 0.20, "targets": 0.20, "walkable": 0.25}
NEARBY_KM = 12  # two regions count as one patch if their centres are this close
PLACES = Path(r"C:\uni\sem 3\enterprenuership\review-study\work\run\places_clean.csv")  # read only

# region centres from the listing coordinates (only the distances leave this script)
_pts = {}
for row in csv.DictReader(open(PLACES, encoding="utf-8")):
    _pts.setdefault(row["region"], []).append((float(row["lat"]), float(row["lon"])))
_centre = {k: (sum(a for a, _ in v) / len(v), sum(b for _, b in v) / len(v)) for k, v in _pts.items()}


def km(a, b):
    (la1, lo1), (la2, lo2) = _centre[a], _centre[b]
    x = math.radians(lo2 - lo1) * math.cos(math.radians((la1 + la2) / 2))
    return 6371 * math.hypot(x, math.radians(la2 - la1))


raw = {}
for r, v in m["regions"].items():
    mk = m["market"]["regions"][r]
    raw[r] = {
        "a_or_d": v["a_or_d"],
        "a_or_d_low": v["range"][0],
        "a_or_d_high": v["range"][1],
        "sampled_workshops": v["workshops"],
        "workshops_listed": mk["workshops_found"],
        "independents": mk["independents"],
        "vehicles_per_listed_workshop": mk["vehicles_per_listed_workshop"],
        "median_others_within_2km": float(mk["median_others_within_2km"]),
    }


def scale(key, reverse=False):
    vals = [raw[r][key] for r in raw]
    lo, hi = min(vals), max(vals)
    return {r: ((hi - raw[r][key]) if reverse else (raw[r][key] - lo)) / (hi - lo) for r in raw}


crit = {
    "pain": scale("a_or_d_low"),
    "crowding": scale("vehicles_per_listed_workshop", reverse=True),
    "targets": scale("independents"),
    "walkable": scale("median_others_within_2km"),
}


def score(weights):
    return {r: sum(weights[c] * crit[c][r] for c in crit) for r in raw}


base = score(WEIGHTS)
ranked = sorted(base, key=base.get, reverse=True)

# sensitivity: every weighting on a 0.1 grid
grid = [w for w in itertools.product(range(11), repeat=4) if sum(w) == 10]
top1 = {r: 0 for r in raw}
top2 = {r: 0 for r in raw}
pair_top = {}
for w in grid:
    s = score(dict(zip(crit, [x / 10 for x in w])))
    order = sorted(s, key=s.get, reverse=True)
    top1[order[0]] += 1
    for r in order[:2]:
        top2[r] += 1
    # best nearby pair under this weighting
    best = max(((a, b) for a in raw for b in raw if a < b and km(a, b) <= NEARBY_KM), key=lambda p: s[p[0]] + s[p[1]])
    pair_top[best] = pair_top.get(best, 0) + 1

n = len(grid)
pairs = sorted(pair_top.items(), key=lambda kv: -kv[1])
best_pair = pairs[0][0]

out = {
    "label": "Planning aid, not a forecast. Weights are a judgement call; the sensitivity check tries every weighting.",
    "criteria": {
        "pain": "Low end of the 95% range for the share of negative reviews coded A or D",
        "crowding": "Light vehicles per listed workshop, reversed (fewer cars per workshop scores higher)",
        "targets": "Independent workshops listed on Google Maps",
        "walkable": "Median other workshops within 2 km",
    },
    "weights": WEIGHTS,
    "weightings_tried": n,
    "regions": {
        r: {
            **raw[r],
            **{f"{c}_scaled": round(crit[c][r], 3) for c in crit},
            "score": round(base[r], 3),
            "rank": ranked.index(r) + 1,
            "top1_share": round(top1[r] / n, 3),
            "top2_share": round(top2[r] / n, 3),
        }
        for r in raw
    },
    "nearby_km": NEARBY_KM,
    "distances_km": {f"{a} to {b}": round(km(a, b), 1) for a in sorted(raw) for b in sorted(raw) if a < b},
    "best_nearby_pair": {
        "default_weights": max(((a, b) for a in raw for b in raw if a < b and km(a, b) <= NEARBY_KM),
                               key=lambda p: base[p[0]] + base[p[1]]),
        "most_often_across_weightings": best_pair,
        "share_of_weightings": round(pairs[0][1] / n, 3),
        "all": {" + ".join(p): round(c / n, 3) for p, c in pairs},
    },
}
json.dump(out, open(ROOT / "data" / "region_score.json", "w", encoding="utf-8"), indent=2)

with open(ROOT / "powerbi" / "data" / "region_score.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    cols = ["pain_scaled", "crowding_scaled", "targets_scaled", "walkable_scaled", "score", "rank",
            "top1_share", "top2_share"]
    w.writerow(["region", "a_or_d_low", "vehicles_per_listed_workshop", "independents",
                "median_others_within_2km"] + cols)
    for r in ranked:
        o = out["regions"][r]
        w.writerow([r, o["a_or_d_low"], o["vehicles_per_listed_workshop"], o["independents"],
                    o["median_others_within_2km"]] + [o[c] for c in cols])

print(f"{'region':12} score rank  top1  top2   pain crowd targ walk")
for r in ranked:
    o = out["regions"][r]
    print(f"{r:12} {o['score']:.3f} {o['rank']:>4} {o['top1_share']:5.0%} {o['top2_share']:5.0%}  "
          f"{o['pain_scaled']:.2f} {o['crowding_scaled']:.2f} {o['targets_scaled']:.2f} {o['walkable_scaled']:.2f}")
print("best pair (default):", out["best_nearby_pair"]["default_weights"])
print("best pair across weightings:", out["best_nearby_pair"]["all"])
