"""RepairFair review model.

Reads the private 180-workshop run (research/private/run_180/) and writes aggregates only to
data/review_model.json. No review text, workshop names, reviewer names or place ids leave this script.

Rerun:
    python research/private/run_180/build_codes.py
    python research/private/run_180/results.py
    python model/review_model.py

All review figures are AI-coded (Claude, with Gemini as a blind second coder) and not yet checked
by a person. They describe 1 and 2 star Google reviews of a random sample of Sydney independent
workshops, not all workshops or all jobs.
"""
import csv
import json
import math
import statistics as st
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "research" / "private" / "run_180"
MARKET = ROOT / "research" / "private" / "market-research-new" / "cleaned"
ORIGINAL = Path(r"C:\uni\sem 3\enterprenuership\review-study\work\run")  # read only
OUT = ROOT / "data" / "review_model.json"

PRO_PRICE = 49
WORKSHOPS_FOUND = 607


def read(p):
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def ad(code):
    return "A" in code or "D" in code


def r3(x):
    return None if x is None else round(x, 3)


def avg_stars(c):
    n = sum(c.values())
    return sum(k * v for k, v in c.items()) / n if n else None


def rating_impact(sample, codes):
    """Each workshop's average from its star counts, with and without its A or D reviews."""
    ad_by = {}
    for r in codes:
        if ad(r["code"]):
            ad_by.setdefault(r["workshop_id"], {1: 0, 2: 0})[int(r["rating"])] += 1
    rows = []
    for w, s in sample.items():
        c = {k: int(s[f"stars_{k}"]) for k in range(1, 6)}
        if not sum(c.values()):
            continue
        before = avg_stars(c)
        rm = ad_by.get(w, {1: 0, 2: 0})
        after_c = dict(c)
        for k in (1, 2):
            after_c[k] = max(0, c[k] - rm[k])
        after = avg_stars(after_c)
        rows.append((w, before, after, rm[1] + rm[2]))
    gains = [a - b for _, b, a, _ in rows]
    with_ad = [a - b for _, b, a, n in rows if n]
    cross = sum(1 for _, b, a, _ in rows if b < 4.5 <= a)
    q = st.quantiles(with_ad, n=4) if len(with_ad) >= 4 else None
    return {
        "workshops": len(rows),
        "workshops_with_a_or_d": len(with_ad),
        "median_gain_all_workshops": r3(st.median(gains)),
        "median_gain_workshops_with_a_or_d": r3(st.median(with_ad)) if with_ad else None,
        "gain_interquartile_range_workshops_with_a_or_d": [r3(q[0]), r3(q[2])] if q else None,
        "max_gain": r3(max(gains)),
        "move_above_4_5": cross,
        "below_4_5_now": sum(1 for _, b, _, _ in rows if b < 4.5),
        "assumption": ("Assumes each A or D review would not have been written if the extra work had been "
                       "approved in writing first. Averages use the listing's star counts; only coded 1 and 2 "
                       "star reviews with text are removed, so this is a lower bound for workshops with more "
                       "than 28 low reviews."),
    }


def owner_replies():
    rev = [r for r in read(RUN / "reviews_clean.csv") if r["rating"] in ("1", "2")]
    out = {"reviews": len(rev),
           "with_owner_reply": r3(sum(r["owner_replied"] == "1" for r in rev) / len(rev)),
           "replies_disputing_customer": sum(r["owner_disputes"] == "1" for r in rev)}
    replied = sum(r["owner_replied"] == "1" for r in rev)
    out["disputing_share_of_replies"] = r3(out["replies_disputing_customer"] / replied) if replied else None
    out["by_half"] = {}
    for h in ("original", "new"):
        L = [r for r in rev if r["half"] == h]
        rp = sum(r["owner_replied"] == "1" for r in L)
        out["by_half"][h] = {"reviews": len(L), "with_owner_reply": r3(rp / len(L)),
                             "disputing": sum(r["owner_disputes"] == "1" for r in L)}
    out["note"] = ("Includes 1 and 2 star reviews without text. Disputes in the new half come from a keyword "
                   "rule on the reply; the original half used an earlier flag, so the halves are not measured "
                   "identically.")
    return out


def multilevel(codes, sample):
    """Exploratory: what goes with an A or D review, allowing for workshops differing from each other."""
    try:
        import numpy as np
        import pandas as pd
        import statsmodels.formula.api as smf
        from statsmodels.genmod.bayes_mixed_glm import BinomialBayesMixedGLM
        import statsmodels.api as sm
    except ImportError:
        return None
    df = pd.DataFrame([{
        "y": int(ad(r["code"])), "ws": r["workshop_id"], "region": r["region"],
        "two_star": int(r["rating"] == "2"), "owner_replied": int(r["owner_replied"]),
        "new_half": int(r["half"] == "new"),
        "listing_rating": float(sample[r["workshop_id"]]["rating"]),
        "log_reviews": math.log(int(sample[r["workshop_id"]]["review_count"])),
    } for r in codes])
    df["listing_rating_c"] = df["listing_rating"] - df["listing_rating"].mean()
    df["log_reviews_c"] = df["log_reviews"] - df["log_reviews"].mean()
    f = "y ~ listing_rating_c + log_reviews_c + two_star + owner_replied + new_half + C(region, Treatment('Inner West'))"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        mm = BinomialBayesMixedGLM.from_formula(f, {"ws": "0 + C(ws)"}, df).fit_vb()
        gee = smf.gee(f, "ws", df, family=sm.families.Binomial(),
                      cov_struct=sm.cov_struct.Exchangeable()).fit()
    sd = float(np.exp(mm.vcp_mean[0]))
    icc = sd ** 2 / (sd ** 2 + math.pi ** 2 / 3)
    names = mm.model.exog_names
    fe = {}
    for i, n in enumerate(names):
        if n == "Intercept":
            continue
        m, s = mm.fe_mean[i], mm.fe_sd[i]
        g_or = math.exp(gee.params[n])
        lo, hi = (math.exp(x) for x in gee.conf_int().loc[n])
        fe[n.replace("C(region, Treatment('Inner West'))[T.", "region: ").replace("]", "")] = {
            "odds_ratio_mixed": r3(math.exp(m)),
            "range_mixed": [r3(math.exp(m - 1.96 * s)), r3(math.exp(m + 1.96 * s))],
            "odds_ratio_gee": r3(g_or), "range_gee": [r3(lo), r3(hi)],
        }
    return {
        "label": "exploratory",
        "outcome": "review coded A or D",
        "method": ("Logistic regression with a random intercept per workshop (statsmodels BinomialBayesMixedGLM, "
                   "variational Bayes), checked against GEE with exchangeable correlation clustered on workshop. "
                   "Listing rating and log review count are centred. Region baseline: Inner West."),
        "reviews": len(df), "workshops": int(df["ws"].nunique()),
        "workshop_sd_log_odds": r3(sd),
        "icc": r3(icc),
        "terms": fe,
        "not_included": "Reviews per year: listing age is not available, so review count stands in for size.",
    }


def market(orig_results):
    dens = orig_results["density"]
    found = sum(v["workshops_found"] for v in dens.values())
    ind = sum(v["independents"] for v in dens.values())
    tf = {r["region"]: r for r in read(MARKET / "tfnsw_sydney_region_summary.csv")}
    abs_nsw = next(r for r in read(MARKET / "abs_9419_summary_rates.csv")
                   if r["state"] == "New South Wales" and r["financial_year"] == "2024-25")
    return {
        "workshops_found": found, "independent_share": r3(ind / found),
        "regions": {k: {"workshops_found": v["workshops_found"], "independents": v["independents"],
                        "median_others_within_2km": v["median_others_within_2km"],
                        "light_vehicles_registered": int(tf[k]["light_vehicles_exact"]),
                        "vehicles_per_listed_workshop": int(tf[k]["vehicles_per_listed_workshop"])}
                    for k, v in dens.items()},
        "vehicles_snapshot_month": next(iter(tf.values()))["snapshot_month"],
        "nsw_businesses_anzsic_9419": {
            "financial_year": abs_nsw["financial_year"], "operating_end": int(abs_nsw["operating_end"]),
            "entry_rate_pct": float(abs_nsw["entry_rate_pct"]), "exit_rate_pct": float(abs_nsw["exit_rate_pct"]),
            "note": "ABS Counts of Australian Businesses, ANZSIC 9419 (Other Automotive Repair and Maintenance). Businesses, not workshops.",
        },
        "sources": ["Google Maps listings found Oct 2026 (21 councils)",
                    "Transport for NSW registration data by LGA",
                    "ABS Counts of Australian Businesses (8165.0), ANZSIC 9419"],
    }


def revenue():
    return {"label": "illustrative, not a forecast",
            "workshops_found": WORKSHOPS_FOUND, "price_per_month": PRO_PRICE,
            "scenarios": [{"adoption": a, "workshops": round(WORKSHOPS_FOUND * a),
                           "annual_revenue": round(WORKSHOPS_FOUND * a) * PRO_PRICE * 12}
                          for a in (0.02, 0.05, 0.10)],
            "note": "Workshops rounded to whole numbers before multiplying. Sydney listings found only; free tier not counted."}


def main():
    res = json.load(open(RUN / "results.json", encoding="utf-8"))
    codes = read(RUN / "codes.csv")
    sample = {r["workshop_id"]: r for r in read(RUN / "sample.csv")}
    orig = json.load(open(ORIGINAL / "results.json", encoding="utf-8"))
    ai60 = json.load(open(ORIGINAL / "check" / "ai_agreement.json", encoding="utf-8"))

    model = {
        "label": "AI-coded; a person checked a random 60 of them",
        "data": {"workshops_sampled": res["workshops_sampled"], "workshops_with_coded_reviews": res["workshops"],
                 "reviews_coded": res["reviews_coded"],
                 "what": "1 and 2 star Google reviews with text, up to 28 lowest-rated per workshop",
                 "regions": {k: {"workshops": v["workshops"], "reviews": v["reviews"]} for k, v in res["regions"].items()},
                 "gaps": ["One sampled workshop returned no reviews", "East has 25 workshops, not 30: only 10 more were eligible",
                          "Dates for the new half are accurate to the year only"]},
        "complaint_mix": res["ranking"],
        "surprise_bill": {
            "definition": "Review says the bill went above a quote, work was done without approval (A), or the work was not needed (D)",
            "a_or_d": res["a_or_d"], "range": res["a_or_d_95_range"],
            "range_method": "Workshop bootstrap stratified by region, 10,000 draws",
            "a": res["a"], "d": res["d"], "b_pricing_unclear": res["b"],
            "checks": res["checks"],
            "weighted_by_listed_independents": res["weighted_by_listed_independents"]["a_or_d"],
            "halves": res["halves"],
            "both_coders_agree": (res.get("second_coder") or {}).get("both_a_or_d"),
            "both_coders_agree_range": (res.get("second_coder") or {}).get("both_a_or_d_range"),
            "amounts": res["amounts"],
            "job_type": res["job_type"],
        },
        "good_workshops_too": res["workshops_rated_4_5_plus"],
        "rating_impact": rating_impact(sample, codes),
        "owner_replies": owner_replies(),
        "regions": {k: {"a_or_d": v["a_or_d"], "range": v["range"], "reviews": v["reviews"], "workshops": v["workshops"]}
                    for k, v in res["regions"].items()},
        "market": market(orig),
        "illustrative_revenue": revenue(),
        "coder_agreement": {
            "original_60_review_check": ai60,
            "gemini_blind_all_reviews": res.get("second_coder"),
            "human_check": res.get("human_check"),
        },
        "what_goes_with_a_or_d": multilevel(codes, sample),
    }
    OUT.parent.mkdir(exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(model, f, indent=1)

    sb, ri = model["surprise_bill"], model["rating_impact"]
    print(f"Reviews coded: {res['reviews_coded']} from {res['workshops']} workshops")
    print(f"A or D: {sb['a_or_d']:.1%} (range {sb['range'][0]:.1%} to {sb['range'][1]:.1%}); A {sb['a']:.1%}, D {sb['d']:.1%}")
    if sb["both_coders_agree"] is not None:
        print(f"A or D where both AI coders agree: {sb['both_coders_agree']:.1%}")
    print(f"Workshops rated 4.5+: {model['good_workshops_too']['with_at_least_one_a_or_d']} of "
          f"{model['good_workshops_too']['workshops']} have at least one A or D review")
    print(f"Rating impact: median gain {ri['median_gain_workshops_with_a_or_d']} stars for workshops with A or D; "
          f"{ri['move_above_4_5']} would move above 4.5")
    m = model["what_goes_with_a_or_d"]
    if m:
        print(f"Multilevel model: ICC {m['icc']}")
    print(f"Wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
