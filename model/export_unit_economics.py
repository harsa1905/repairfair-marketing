"""Export the recalculated unit economics workbook to CSVs for the Power BI page.

Run after model/unit_economics.py and a recalculation (Excel), so the cached values are current:
  python model/export_unit_economics.py

Writes:
  powerbi/data/price_test.csv        one row per test price: margin, payback, lifetime ratio
  powerbi/data/messaging_setups.csv  three ways to send messages: cost per quote and per month
Planning aid, not a forecast: every cost and usage figure is an assumption.
"""
import csv
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
wb = load_workbook(ROOT / "research" / "gtm" / "unit_economics.xlsx", data_only=True)

ue = {row[0]: row[1:4] for row in wb["Unit economics"].iter_rows(values_only=True) if row[0]}
need = ["Price a month", "Margin per paying workshop a month", "Margin as a share of price",
        "Months to earn back the cost to win one", "Months to earn back the cash cost only",
        "Lifetime margin / cost to win", "Monthly cost of a Pro workshop"]
for k in need:
    if k not in ue or ue[k][0] is None:
        raise SystemExit(f"missing or not recalculated: {k}. Recalculate the workbook in Excel first.")

with open(ROOT / "powerbi" / "data" / "price_test.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["price_label", "price", "cost_to_serve", "margin", "margin_share", "payback_months",
                "payback_months_cash", "lifetime_to_cost_to_win", "sort"])
    for i in range(3):
        price = ue["Price a month"][i]
        w.writerow([f"${price:.0f}", price, round(ue["Monthly cost of a Pro workshop"][0], 2),
                    round(ue["Margin per paying workshop a month"][i], 2),
                    round(ue["Margin as a share of price"][i], 4),
                    round(ue["Months to earn back the cost to win one"][i], 1),
                    round(ue["Months to earn back the cash cost only"][i], 1),
                    round(ue["Lifetime margin / cost to win"][i], 2), i + 1])

s = list(wb["Sensitivity"].iter_rows(values_only=True))
start = next(i for i, r in enumerate(s) if r[0] == "Set-up") + 1
short = {
    "All automatic, texts only": "Everything automatic, by text",
    "All automatic, WhatsApp first then text": "Everything automatic, WhatsApp first",
    "Quote from the workshop's phone, reminder automatic (the model)": "Quote from the workshop's phone",
}
with open(ROOT / "powerbi" / "data" / "messaging_setups.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["setup", "messaging_per_quote", "monthly_cost_to_serve", "margin_at_49", "sort"])
    for j, r in enumerate(s[start:start + 3]):
        if r[1] is None:
            raise SystemExit("Sensitivity sheet not recalculated.")
        w.writerow([short[r[0]], round(r[1], 3), round(r[2], 2), round(r[3], 2), j + 1])

print("wrote powerbi/data/price_test.csv and powerbi/data/messaging_setups.csv")
