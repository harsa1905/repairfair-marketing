"""Export an anonymised star schema for Power BI.

Reads the private run_180 files (codes, sample, Gemini codes, disputed items) and
data/review_model.json. Writes CSVs to powerbi/data/. No review text, names, place ids,
suburbs, coordinates, exact dates or exact listing figures leave this script:
  - workshops get a new random key (W001...), not the private id
  - reviews get a new random key, published date is reduced to the year
  - listing rating and review count are banded, so a workshop cannot be looked up again
Run: python model/powerbi_export.py
"""
import csv
import collections
import datetime as dt
import glob
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIV = ROOT / "research" / "private" / "run_180"
OUT = ROOT / "powerbi" / "data"
OUT.mkdir(parents=True, exist_ok=True)
rng = random.Random("repairfair-powerbi")


def read(p, enc="utf-8"):
    with open(p, encoding=enc, newline="") as f:
        return list(csv.DictReader(f))


def write(name, header, rows):
    with open(OUT / f"{name}.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"{name}: {len(rows)} rows")


codes = read(PRIV / "codes.csv")
sample = read(PRIV / "sample.csv")
model = json.load(open(ROOT / "data" / "review_model.json", encoding="utf-8"))

# ---- workshops ----
ws_ids = [s["workshop_id"] for s in sample]
rng.shuffle(ws_ids)
wkey = {w: f"W{i + 1:03d}" for i, w in enumerate(ws_ids)}
coded_n = collections.Counter(r["workshop_id"] for r in codes)
ad_n = collections.Counter(r["workshop_id"] for r in codes if "A" in r["code"] or "D" in r["code"])


def rating_band(x):
    x = float(x)
    return "4.5 and above" if x >= 4.5 else "4.0 to 4.4" if x >= 4.0 else "3.5 to 3.9" if x >= 3.5 else "below 3.5"


def size_band(n):
    n = int(n)
    return "under 50" if n < 50 else "50 to 149" if n < 150 else "150 to 399" if n < 400 else "400 and over"


band_order = {"below 3.5": 1, "3.5 to 3.9": 2, "4.0 to 4.4": 3, "4.5 and above": 4,
              "under 50": 1, "50 to 149": 2, "150 to 399": 3, "400 and over": 4}
rows = []
for s in sorted(sample, key=lambda s: wkey[s["workshop_id"]]):
    w = s["workshop_id"]
    rb, sb = rating_band(s["rating"]), size_band(s["review_count"])
    rows.append([wkey[w], s["region"], s["half"], int(s["chain"]), rb, band_order[rb], sb, band_order[sb],
                 coded_n[w], ad_n[w], int(ad_n[w] > 0)])
write("dim_workshop", ["workshop_key", "region", "sample_half", "is_chain", "rating_band", "rating_band_order",
                       "size_band", "size_band_order", "coded_reviews", "a_or_d_reviews", "has_a_or_d"], rows)

# ---- reviews ----
gem = {}
for f in glob.glob(str(PRIV / "gemini" / "o25" / "g_*.txt")):
    for line in open(f, encoding="utf-8"):
        p = line.strip().split(",")
        if len(p) >= 2 and p[0][:1] in "RN" and p[0][1:].isdigit():
            gem[p[0]] = p[1]
rids = [r["review_id"] for r in codes]
rng.shuffle(rids)
rkey = {r: i + 1 for i, r in enumerate(rids)}


def year(r):
    v = r["published"]
    try:
        return dt.datetime.fromtimestamp(int(v) / 1000, dt.timezone.utc).year
    except ValueError:
        return int(str(v)[:4]) if str(v)[:4].isdigit() else ""


rows, topics = [], []
for r in sorted(codes, key=lambda r: rkey[r["review_id"]]):
    c, g = r["code"], gem.get(r["review_id"], "")
    a, d = int("A" in c), int("D" in c)
    gad = int("A" in g or "D" in g) if g else ""
    rows.append([rkey[r["review_id"]], wkey[r["workshop_id"]], r["region"], r["half"], int(r["rating"]), year(r),
                 c, a, d, int(a or d), int("B" in c), int("C" in c), r["job_type"] or "not coded",
                 int(r["owner_replied"] or 0), int(r["owner_disputes"] or 0), int(r["suspicious"] or 0),
                 int(r["unsure"] or 0), g, gad, int(gad == 1 and (a or d))])
    for t in r["topics"]:
        if t in "WSTP":
            topics.append([rkey[r["review_id"]], t])
write("fact_review", ["review_key", "workshop_key", "region", "sample_half", "stars", "year", "code", "is_a", "is_d",
                      "is_a_or_d", "is_b", "is_c", "job_type", "owner_replied", "owner_disputes", "flagged_suspicious",
                      "coder_unsure", "gemini_code", "gemini_a_or_d", "both_coders_a_or_d"], rows)
write("bridge_review_topic", ["review_key", "topic_code"], topics)

items = read(PRIV / "items" / "disputed_items.csv")
write("fact_disputed_item", ["review_key", "item_code"], [[rkey[i["review_id"]], i["item"]] for i in items])

# ---- small dimensions ----
single = {"0": "None of these", "A": "Bill above quote or no approval", "B": "Pricing unclear",
          "C": "Clear quote praised", "D": "Work not needed"}
short = {"A": "Above quote", "B": "Unclear", "C": "Clear quote", "D": "Not needed"}
write("dim_code", ["code", "code_label", "has_a_or_d"], [
    [c, single[c] if c in single else " + ".join(short[x] for x in c.split("+")), int("A" in c or "D" in c)]
    for c in sorted({r["code"] for r in codes})])
write("dim_topic", ["topic_code", "topic"], [["W", "Workmanship"], ["S", "Staff"], ["T", "Time"], ["P", "Price"]])
write("dim_job_type", ["job_type", "job_order", "app_feature"], [
    ["inspection", 1, "Inspection mode: photo per failed item, pass/fail list"],
    ["service", 2, "Service checklist: extras need a tap to approve"],
    ["repair", 3, "Variation approval: new price before extra work"],
    ["other", 4, ""], ["unclear", 5, ""], ["not coded", 6, ""]])
labels = {"tyres": "Tyres and alignment", "brakes": "Brakes", "wipers": "Wiper blades", "lights": "Lights and bulbs",
          "suspension": "Suspension", "battery": "Battery and charging", "leak": "Claimed leak",
          "service_items": "Extra service items", "engine_trans": "Engine and gearbox", "cooling_ac": "Cooling and air con",
          "steering": "Steering", "body": "Body", "fees": "Fees and charges", "other": "Other",
          "unspecified": "Not said"}
write("dim_item", ["item_code", "item", "photo_provable"], [
    [k, v, int(k in {"tyres", "brakes", "wipers", "lights", "suspension", "battery", "leak", "body", "cooling_ac", "steering"})]
    for k, v in labels.items()])
years = sorted({x[5] for x in rows if x[5] != ""})
write("dim_year", ["year", "from_2022_on"], [[y, int(y >= 2022)] for y in years])

m = model["market"]["regions"]
write("dim_region", ["region", "workshops_found", "independents", "light_vehicles", "vehicles_per_listed_workshop",
                     "median_others_within_2km", "sampled_workshops", "a_or_d_low", "a_or_d_high"], [
    [k, v["workshops_found"], v["independents"], v["light_vehicles_registered"], v["vehicles_per_listed_workshop"],
     v["median_others_within_2km"], model["regions"][k]["workshops"], *model["regions"][k]["range"]]
    for k, v in m.items()])

# ---- ranges computed in Python (bootstrap), shown beside DAX point estimates ----
sb = model["surprise_bill"]
rng_rows = [["All reviews", "a_or_d", sb["a_or_d"], *sb["range"]],
            ["Both coders agree", "a_or_d", sb["both_coders_agree"], *sb["both_coders_agree_range"]]]
for h, v in sb["halves"].items():
    rng_rows.append([f"Half: {h}", "a_or_d", v["a_or_d"], *v["range"]])
for k, v in model["regions"].items():
    rng_rows.append([f"Region: {k}", "a_or_d", v["a_or_d"], *v["range"]])
write("ranges", ["scope", "measure", "point", "low_95", "high_95"], rng_rows)

# ---- safety check: nothing private in the output ----
priv_ids = {s["workshop_id"] for s in sample} | {r["review_id"] for r in codes}
names = {s["title"].lower() for s in sample} | {s["suburb"].lower() for s in sample if s["suburb"]}
for f in OUT.glob("*.csv"):
    txt = f.read_text(encoding="utf-8")
    cells = set(txt.replace("\n", ",").split(","))
    assert not (cells & priv_ids), f"private id in {f.name}"
    low = txt.lower()
    assert not any(n in low for n in names if len(n) > 5), f"name in {f.name}"
    assert chr(0x2013) not in txt and chr(0x2014) not in txt, f"dash in {f.name}"
print("checked: no private ids, names, suburbs or dashes")
