"""Build research/gtm/unit_economics.xlsx: cost per quote, cost to win a workshop, and what each
test price ($29, $49, $79 a month, ex GST) leaves after costs.

Every input sits on the Assumptions sheet in blue with its basis written next to it. All the
outputs are formulas, so changing an input changes everything. This is a planning aid with
placeholder costs, not a forecast: RepairFair has no customers.

Run: python model/unit_economics.py   (then recalculate, e.g. scripts/recalc.py from the xlsx skill)
"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research" / "gtm" / "unit_economics.xlsx"

F = "Arial"
BLUE = Font(name=F, color="0000FF")
BLACK = Font(name=F)
GREEN = Font(name=F, color="008000")
BOLD = Font(name=F, bold=True)
H1 = Font(name=F, bold=True, size=14)
GREY = Font(name=F, color="666666", italic=True, size=9)
KEY = PatternFill("solid", fgColor="FFFF00")
HEAD = PatternFill("solid", fgColor="DDEBEA")
THIN = Border(bottom=Side(style="thin", color="999999"))
MONEY = '$#,##0.00;($#,##0.00);"-"'
MONEY0 = '$#,##0;($#,##0);"-"'
PCT = '0.0%;(0.0%);"-"'
NUM = '#,##0.0;(#,##0.0);"-"'
INT = '#,##0;(#,##0);"-"'

wb = Workbook()

# ---------------------------------------------------------------- Read me
rm = wb.active
rm.title = "Read me"
lines = [
    ("RepairFair: unit economics and price test", H1),
    ("Planning aid, not a forecast. RepairFair is a working prototype with no customers, so every cost and usage figure is an assumption.", BLACK),
    ("", BLACK),
    ("How to use it", BOLD),
    ("1. Change the blue cells on the Assumptions sheet. Yellow cells are the ones that matter most.", BLACK),
    ("2. Unit economics shows, for each test price, the margin per paying workshop, the cost to win one, and the months to earn that back.", BLACK),
    ("3. Sensitivity shows payback months for different quote volumes, because quotes per month is the biggest unknown, and compares three ways of sending messages.", BLACK),
    ("", BLACK),
    ("Colours", BOLD),
    ("Blue text: an input you can change. Black: a formula. Green: a figure pulled from another sheet. Yellow fill: key assumption.", BLACK),
    ("", BLACK),
    ("Prices are ex GST, per workshop, any number of users. Pilot figures (visits, pilots, paying) are the targets in GTM_PLAN.md, not results.", BLACK),
    ("Built by model/unit_economics.py.", GREY),
]
for i, (t, f) in enumerate(lines, 1):
    rm.cell(i, 1, t).font = f
rm.column_dimensions["A"].width = 130

# ---------------------------------------------------------------- Assumptions
a = wb.create_sheet("Assumptions")
a["A1"] = "Assumptions"
a["A1"].font = H1
for c, h in enumerate(["Input", "Value", "Unit", "Basis"], 1):
    cell = a.cell(3, c, h)
    cell.font = BOLD
    cell.fill = HEAD
a.column_dimensions["A"].width = 44
a.column_dimensions["B"].width = 12
a.column_dimensions["C"].width = 18
a.column_dimensions["D"].width = 110

rows = [
    ("Prices to test", None, None, None, None, False),
    ("price_low", "Test price, low", 29, "$ a month", "Bottom of the $29 to $79 range 4 of 10 interviewed owners named (what they said, not sales)", True),
    ("price_mid", "Test price, middle", 49, "$ a month", "The class plan's price; middle of the stated range", True),
    ("price_high", "Test price, high", 79, "$ a month", "Top of the stated range; still under MechanicDesk ($85) and Workshop Software ($119) ex GST", True),
    ("Payments", None, None, None, None, False),
    ("pay_pct", "Card fee, percentage", 0.0175, "of each charge", "Assumed typical AU domestic card rate. Check the payment provider's current price.", False),
    ("pay_fixed", "Card fee, fixed", 0.30, "$ per charge", "Assumed. Check the payment provider's current price.", False),
    ("How messages are sent", None, None, None, None, False),
    ("phone_share", "Quotes sent from the workshop's own phone", 0.80, "of quotes", "Placeholder. The app opens the phone's Messages or WhatsApp with the link filled in and the mechanic taps send: free to us, and it comes from a number the driver knows. The rest go automatically.", True),
    ("auto_per_quote", "Automated messages per quote, besides the quote itself", 1, "messages", "The can wait reminder. The approval receipt shows on the approval page with an email copy, so it is not a message. High estimate: not every quote has a can wait item.", False),
    ("sms_cost", "Cost per text message", 0.10, "$ per text", "MechanicDesk charges workshops 10c a text (its listed rate), so this is a high estimate of what a text costs us.", True),
    ("wa_share", "Drivers reached on WhatsApp", 0.50, "of drivers", "Placeholder. 83% of Australian adults used some messaging app in 2025 (ACMA), but WhatsApp's own share is not confirmed. Automated messages try WhatsApp first and send a text if the number isn't on WhatsApp.", True),
    ("wa_cost", "Cost per delivered WhatsApp utility message", 0.0148, "$ per message", "Meta's AUD list rate for Rest of Asia Pacific (which includes Australia), effective 1 Oct 2026 (research/gtm/raw/meta_rates/). Volume tiers can lower it. Meta charges only for delivered messages, so a failed attempt before the text costs nothing.", True),
    ("allowance", "Automated messages included in Pro each month", 100, "messages", "Proposal. Above it, each automated message is charged to the workshop. Free workshops send from their own phone only (reminders are a Pro feature).", False),
    ("over_price", "Charge per automated message over the allowance", 0.10, "$ per message", "Proposal, in line with MechanicDesk's 10c a text.", False),
    ("For comparison only (earlier set-ups)", None, None, None, None, False),
    ("cmp_texts", "Texts a quote when everything is sent automatically", 3, "texts", "Quote link, approval receipt, one reminder.", False),
    ("cmp_wa_paid", "Paid WhatsApp messages a quote when everything is sent automatically", 2, "messages", "Quote and reminder are paid utility templates; the receipt answers the driver's reply, a free service message (first 1,000 a month per number).", False),
    ("Cost per quote", None, None, None, None, False),
    ("ai_share", "Quotes drafted with AI", 0.70, "of quotes", "AI drafting is optional. Assumption.", False),
    ("ai_cost", "AI cost per drafted quote", 0.05, "$ per quote", "Placeholder. Check against current model pricing for the prompt and quote length used.", True),
    ("storage_cost", "Photo storage per quote or report", 0.005, "$", "Placeholder.", False),
    ("Usage", None, None, None, None, False),
    ("quotes_pro", "Quotes a month, Pro workshop", 60, "quotes", "About 15 a week. The biggest unknown: measure it in the pilot.", True),
    ("insp_pro", "Inspection reports a month, Pro workshop", 20, "reports", "About 5 a week, the pilot target.", False),
    ("quotes_free", "Quotes a month, Free workshop", 20, "quotes", "The free plan's limit (about 20 a month).", False),
    ("insp_free", "Inspection reports a month, Free workshop", 20, "reports", "Same as Pro. Assumption.", False),
    ("Fixed costs", None, None, None, None, False),
    ("fixed_month", "Hosting, domain and tools", 60, "$ a month", "Placeholder.", False),
    ("Winning workshops (pilot targets from GTM_PLAN.md)", None, None, None, None, False),
    ("visits", "Workshops visited", 60, "visits", "Target, not a result.", False),
    ("pilots", "Pilots started", 10, "workshops", "Target, not a result.", False),
    ("paying", "Paying at month 3", 5, "workshops", "Target, not a result.", True),
    ("hrs_visit", "Hours per visit, including travel", 0.75, "hours", "Assumption.", False),
    ("hrs_prep", "Hours to prepare the owner's review check", 0.5, "hours per visit", "Assumption. Coding a workshop's 1 and 2 star reviews and printing one page.", False),
    ("print_visit", "Printing per visit", 1.50, "$ per visit", "Assumption. Sales sheet plus review check.", False),
    ("hrs_setup", "Set-up hours per pilot", 3, "hours", "Load the price book, sit in on the first quotes. Assumption.", False),
    ("hrs_checkin", "Check-in hours per pilot over the pilot", 6, "hours", "30 minutes a week for 12 weeks. Assumption.", False),
    ("free_months", "Free months for founding workshops", 3, "months", "From GTM_PLAN.md v2.", False),
    ("hour_value", "Value of an hour of founder time", 35, "$ an hour", "Your choice. Time is the main cost of the pilot, so this drives the cost to win a workshop.", True),
    ("Keeping workshops", None, None, None, None, False),
    ("abs_exit", "NSW business exit rate, ANZSIC 9419, 2024-25", 0.115, "a year", "ABS Counts of Australian Businesses (8165.0), cleaned in research/private/market-research-new/. Businesses closing, not cancelling.", False),
    ("churn", "Paying workshops that cancel each month", 0.03, "a month", "Assumption. Must be at least the closure floor below.", True),
]
R = {}
r = 4
for key, label, val, unit, basis, key_flag in rows:
    if label is None:
        a.cell(r, 1, key).font = BOLD
        r += 1
        continue
    a.cell(r, 1, label).font = BLACK
    c = a.cell(r, 2, val)
    c.font = BLUE
    if key_flag:
        c.fill = KEY
    if unit in ("of each charge", "of quotes", "of drivers", "a year", "a month") and isinstance(val, float) and val < 1:
        c.number_format = PCT
    elif unit.startswith("$"):
        c.number_format = MONEY if val < 10 else MONEY0
    else:
        c.number_format = "General"
    a.cell(r, 3, unit).font = BLACK
    a.cell(r, 4, basis).font = GREY if basis.startswith("Placeholder") else BLACK
    R[key] = f"Assumptions!$B${r}"
    r += 1

# derived floor for churn
a.cell(r, 1, "Closure floor, as a monthly rate").font = BLACK
a.cell(r, 2, f"=1-(1-{R['abs_exit'].split('!')[1]})^(1/12)").number_format = PCT
a.cell(r, 3, "a month").font = BLACK
a.cell(r, 4, "Monthly equivalent of the ABS exit rate. Cancellations can't be lower than closures.").font = BLACK
R["churn_floor"] = f"Assumptions!$B${r}"
r += 1

# ---------------------------------------------------------------- Unit economics
u = wb.create_sheet("Unit economics")
u["A1"] = "Unit economics by test price (ex GST, per workshop)"
u["A1"].font = H1
u["A2"] = "Planning aid, not a forecast. Inputs on the Assumptions sheet."
u["A2"].font = GREY
u.column_dimensions["A"].width = 52
for col in "BCD":
    u.column_dimensions[col].width = 14
u.column_dimensions["E"].width = 70
heads = ["", "Low", "Middle", "High", "How it is worked out"]
for c, h in enumerate(heads, 1):
    cell = u.cell(4, c, h)
    cell.font = BOLD
    cell.fill = HEAD

# per quote and per report costs are the same for every price: compute once in col B, reference in C and D
lines = [
    ("price", "Price a month", [R["price_low"], R["price_mid"], R["price_high"]], MONEY0, "From Assumptions", "link"),
    ("h_cost", "Cost to serve", None, None, None, "head"),
    ("auto_cost", "Cost of one automated message", "={wa_share}*{wa_cost}+(1-{wa_share})*{sms_cost}", MONEY, "WhatsApp first; a text for drivers not on WhatsApp (the failed WhatsApp try is not charged)", "f"),
    ("auto_q", "Automated messages per quote", "=(1-{phone_share})+{auto_per_quote}", NUM, "quotes not sent from the phone + reminders", "f"),
    ("msg_q", "Messaging cost per quote", "=B{auto_q}*B{auto_cost}", MONEY, "automated messages per quote x cost of one", "f"),
    ("cpq", "Cost per quote", "=B{msg_q}+{ai_share}*{ai_cost}+{storage_cost}", MONEY, "messaging + AI share x AI cost + storage", "f"),
    ("sms_share", "Share of the quote cost that is messaging", "=IF(B{cpq}=0,0,B{msg_q}/B{cpq})", PCT, "messaging is most of the cost, so a high-volume shop costs more to serve", "f"),
    ("cpi", "Cost per inspection report", "=(1-{phone_share})*B{auto_cost}+{storage_cost}", MONEY, "sent automatically only when not sent from the phone + storage", "f"),
    ("auto_pro", "Automated messages a month, Pro workshop", "={quotes_pro}*B{auto_q}+{insp_pro}*(1-{phone_share})", NUM, "compare with the allowance", "f"),
    ("var_pro", "Monthly cost of a Pro workshop", "={quotes_pro}*B{cpq}+{insp_pro}*B{cpi}", MONEY, "quotes x cost per quote + reports x cost per report", "f"),
    ("over_rev", "Charges for messages over the allowance", "=MAX(0,B{auto_pro}-{allowance})*{over_price}", MONEY, "(automated messages - allowance, if above) x charge per message", "f"),
    ("fees", "Card fees", "=({price}+B{over_rev})*{pay_pct}+{pay_fixed}", MONEY, "(price + message charges) x card % + fixed fee", "fcol"),
    ("margin", "Margin per paying workshop a month", "={price}+B{over_rev}-B{var_pro}-{fees}", MONEY, "price + message charges - cost to serve - card fees", "fcol"),
    ("margin_pct", "Margin as a share of price", "=IF({price}=0,0,{margin}/{price})", PCT, "", "fcol"),
    ("h_free", "Free plan", None, None, None, "head"),
    ("var_free", "Monthly cost of a Free workshop", "={quotes_free}*({ai_share}*{ai_cost}+{storage_cost})+{insp_free}*{storage_cost}", MONEY, "Free workshops send from their own phone, so only AI and storage. Pure cost.", "f"),
    ("free_carry", "Free workshops one paying workshop covers", "=IF(B{var_free}=0,0,{margin}/B{var_free})", NUM, "margin / cost of a free workshop", "fcol"),
    ("h_cac", "Cost to win a paying workshop (pilot model)", None, None, None, "head"),
    ("cac_time", "Founder time", "=({visits}*({hrs_visit}+{hrs_prep})+{pilots}*({hrs_setup}+{hrs_checkin}))*{hour_value}", MONEY0, "(visits x hours + pilots x set-up and check-in hours) x value of an hour", "f"),
    ("cac_print", "Printing", "={visits}*{print_visit}", MONEY0, "visits x printing", "f"),
    ("cac_free", "Serving pilots free", "={pilots}*{free_months}*B{var_pro}", MONEY0, "pilots x free months x monthly cost of a Pro workshop", "f"),
    ("cac_total", "Total pilot cost", "=B{cac_time}+B{cac_print}+B{cac_free}", MONEY0, "", "f"),
    ("cac", "Cost to win one paying workshop", "=IF({paying}=0,0,B{cac_total}/{paying})", MONEY0, "total / paying workshops", "f"),
    ("cac_cash", "Cash cost to win one, leaving out founder time", "=IF({paying}=0,0,(B{cac_print}+B{cac_free})/{paying})", MONEY0, "(printing + serving pilots free) / paying workshops", "f"),
    ("h_out", "What each price gives back", None, None, None, "head"),
    ("payback", "Months to earn back the cost to win one", '=IF({margin}<=0,"never",B{cac}/{margin})', NUM, "cost to win / monthly margin", "fcol"),
    ("payback_cash", "Months to earn back the cash cost only", '=IF({margin}<=0,"never",B{cac_cash}/{margin})', NUM, "cash cost to win / monthly margin", "fcol"),
    ("life", "Expected months a workshop stays", "=1/MAX({churn},{churn_floor})", NUM, "1 / monthly cancellations (never below the closure floor)", "f"),
    ("ltv", "Margin over a workshop's life", "={margin}*B{life}", MONEY0, "margin x months it stays", "fcol"),
    ("ltv_cac", "Lifetime margin / cost to win", "=IF(B{cac}=0,0,{ltv}/B{cac})", '0.0"x"', "above 3x is a common rule of thumb", "fcol"),
    ("fixed_cover", "Paying workshops needed to cover fixed costs", '=IF({margin}<=0,"never",{fixed_month}/{margin})', NUM, "fixed costs / margin", "fcol"),
    ("h_floor", "Price floors (same for every column)", None, None, None, "head"),
    ("floor_cost", "Lowest price that covers the cost to serve", "=(B{var_pro}+{pay_fixed})/(1-{pay_pct})", MONEY, "Below this, every paying workshop loses money", "f"),
    ("floor_12", "Lowest price that earns back the cost to win in 12 months", "=(B{cac}/12+B{var_pro}+{pay_fixed})/(1-{pay_pct})", MONEY, "Adds a twelfth of the cost to win to the price floor", "f"),
]
row_of = {}
r = 5
for key, *_ in lines:
    row_of[key] = r
    r += 1


def fill(expr, col):
    """Replace {name} with Assumptions refs or same-column row refs, and B{row} with fixed col B refs."""
    out = expr
    for k, ref in R.items():
        out = out.replace("{" + k + "}", ref)
    for k, rr in row_of.items():
        out = out.replace("B{" + k + "}", f"$B${rr}")
        out = out.replace("{" + k + "}", f"{col}{rr}")
    return out


for key, label, expr, fmt, how, kind in lines:
    rr = row_of[key]
    if kind == "head":
        u.cell(rr, 1, label).font = BOLD
        continue
    u.cell(rr, 1, label).font = BLACK
    if kind == "link":
        for i, ref in enumerate(expr):
            c = u.cell(rr, 2 + i, "=" + ref)
            c.font = GREEN
            c.number_format = fmt
    elif kind == "fcol":
        for i, col in enumerate("BCD"):
            c = u.cell(rr, 2 + i, fill(expr, col))
            c.font = BLACK
            c.number_format = fmt
    else:
        c = u.cell(rr, 2, fill(expr, "B"))
        c.font = BLACK
        c.number_format = fmt
        u.cell(rr, 3, "same").font = GREY
        u.cell(rr, 4, "same").font = GREY
    u.cell(rr, 5, how).font = GREY
    for col in range(1, 6):
        u.cell(rr, col).border = THIN

# key outputs highlighted
for key in ("margin", "cac", "cac_cash", "payback", "payback_cash", "ltv_cac", "floor_12"):
    u.cell(row_of[key], 1).font = BOLD

# ---------------------------------------------------------------- Sensitivity
s = wb.create_sheet("Sensitivity")
s["A1"] = "Months to earn back the cost to win a workshop"
s["A1"].font = H1
s["A2"] = "By quotes a month (rows) and price (columns). Everything else from the Assumptions sheet. Planning aid, not a forecast."
s["A2"].font = GREY
s.column_dimensions["A"].width = 30
for col in "BCD":
    s.column_dimensions[col].width = 14
s.cell(4, 1, "Quotes a month, Pro workshop").font = BOLD
s.cell(4, 1).fill = HEAD
for i, (lab, key) in enumerate([("Low", "price_low"), ("Middle", "price_mid"), ("High", "price_high")]):
    c = s.cell(4, 2 + i, "=" + R[key])
    c.font = GREEN
    c.number_format = MONEY0
    c.fill = HEAD
vols = [20, 40, 60, 90, 120, 160]
UE = "'Unit economics'!"
for j, q in enumerate(vols):
    rr = 5 + j
    c = s.cell(rr, 1, q)
    c.font = BLUE
    for i, col in enumerate("BCD"):
        price = f"{col}$4"
        var = f"($A{rr}*{UE}$B${row_of['cpq']}+{R['insp_pro']}*{UE}$B${row_of['cpi']})"
        auto = f"($A{rr}*{UE}$B${row_of['auto_q']}+{R['insp_pro']}*(1-{R['phone_share']}))"
        over = f"(MAX(0,{auto}-{R['allowance']})*{R['over_price']})"
        margin = f"({price}+{over}-{var}-(({price}+{over})*{R['pay_pct']}+{R['pay_fixed']}))"
        # cost to win changes with volume only through the free pilot months
        cac = (f"((({R['visits']}*({R['hrs_visit']}+{R['hrs_prep']})+{R['pilots']}*({R['hrs_setup']}+{R['hrs_checkin']}))"
               f"*{R['hour_value']}+{R['visits']}*{R['print_visit']}+{R['pilots']}*{R['free_months']}*{var})/{R['paying']})")
        cell = s.cell(rr, 2 + i, f'=IF({margin}<=0,"never",{cac}/{margin})')
        cell.number_format = NUM
        cell.font = BLACK
s.cell(5 + len(vols) + 1, 1, "Blue row labels can be changed. 'never' means the price does not cover the cost of serving that many quotes.").font = GREY

r0 = 5 + len(vols) + 4
s.cell(r0, 1, "Three ways to send messages: cost of serving a Pro workshop").font = H1
s.cell(r0 + 1, 1, "Same quote and report volumes, AI and storage costs in each. Message costs and shares from the Assumptions sheet. Message charges over the allowance left out.").font = GREY
for c, h in enumerate(["Set-up", "Messaging per quote", "Monthly cost to serve", "Margin at middle price"], 1):
    cell = s.cell(r0 + 2, c, h)
    cell.font = BOLD
    cell.fill = HEAD
A_ = R
other = f"({A_['ai_share']}*{A_['ai_cost']}+{A_['storage_cost']})"
auto1 = f"({A_['wa_share']}*{A_['wa_cost']}+(1-{A_['wa_share']})*{A_['sms_cost']})"
scen = [
    ("All automatic, texts only", f"{A_['cmp_texts']}*{A_['sms_cost']}", f"{A_['sms_cost']}"),
    ("All automatic, WhatsApp first then text", f"({A_['wa_share']}*{A_['cmp_wa_paid']}*{A_['wa_cost']}+(1-{A_['wa_share']})*{A_['cmp_texts']}*{A_['sms_cost']})", auto1),
    ("Quote from the workshop's phone, reminder automatic (the model)", f"{UE}$B${row_of['msg_q']}", f"(1-{A_['phone_share']})*{auto1}"),
]
for j, (lab, msg, insp) in enumerate(scen):
    rr = r0 + 3 + j
    s.cell(rr, 1, lab).font = BLACK
    s.cell(rr, 2, "=" + msg).number_format = MONEY
    var = f"({A_['quotes_pro']}*({msg}+{other})+{A_['insp_pro']}*({insp}+{A_['storage_cost']}))"
    s.cell(rr, 3, "=" + var).number_format = MONEY
    s.cell(rr, 4, f"={A_['price_mid']}-{var}-({A_['price_mid']}*{A_['pay_pct']}+{A_['pay_fixed']})").number_format = MONEY
    for col in (2, 3, 4):
        s.cell(rr, col).font = BLACK if j < 2 else GREEN
s.column_dimensions["A"].width = 58

for ws in wb.worksheets:
    ws.sheet_view.showGridLines = False
    for row in ws.iter_rows():
        for cell in row:
            if cell.alignment.wrap_text is None:
                cell.alignment = Alignment(vertical="top")

a.freeze_panes = "A4"
OUT.parent.mkdir(parents=True, exist_ok=True)
wb.save(OUT)
print("wrote", OUT)
