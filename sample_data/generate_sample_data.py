"""
UPI Spend Copilot - SIMULATED statement generator (Stage 3)

Run from the project folder (virtual environment on):
    python sample_data/generate_sample_data.py

It writes, into the sample_data/ folder:
    gpay_activity.csv, phonepe_statement.csv, paytm_statement.csv,
    bank_statement.csv, unknown_format_export.csv, EXPECTED_RESULTS.md

Everything here is FICTIONAL: people, merchants, reference numbers, balances.
The random seed is fixed, so you always get exactly the same files.

Period covered: 1 Sep 2026 to 6 Dec 2026.
"""

import csv
import random
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
rng = random.Random(2026)

START, END = date(2026, 9, 1), date(2026, 12, 6)
OPENING_BALANCE = Decimal("80000.00")

# Copy of the starter rules in transactions/management/commands/seed_data.py.
# Used ONLY to predict what the Categorisation Agent will do (EXPECTED_RESULTS.md).
RULES = {
    "Food": ["swiggy", "zomato", "restaurant", "cafe", "dominos", "mcdonald",
             "kfc", "pizza", "starbucks", "biryani", "bakery"],
    "Groceries": ["bigbasket", "blinkit", "zepto", "dmart", "grocery",
                  "supermarket", "instamart", "reliance fresh"],
    "Shopping": ["amazon", "flipkart", "myntra", "ajio", "meesho", "nykaa", "decathlon"],
    "Travel": ["uber", "ola", "rapido", "irctc", "redbus", "makemytrip",
               "indigo", "petrol", "fuel", "metro"],
    "Entertainment": ["netflix", "spotify", "bookmyshow", "hotstar", "youtube",
                      "pvr", "inox", "prime video"],
    "Bills": ["electricity", "tneb", "tangedco", "airtel", "jio", "vodafone",
              "recharge", "broadband", "lpg", "insurance", "house rent"],
    "Healthcare": ["apollo", "pharmacy", "medplus", "hospital", "clinic",
                   "1mg", "pharmeasy", "diagnostic"],
    "Education": ["udemy", "coursera", "school", "college", "tuition",
                  "byjus", "unacademy", "exam fee"],
    "Transfers": ["transfer", "neft", "imps", "sent to"],
}
KEYWORDS = sorted(
    ((kw, cat) for cat, kws in RULES.items() for kw in kws),
    key=lambda pair: -len(pair[0]),          # longest keyword wins
)


def rule_category(text):
    """Whole-word keyword match, longest keyword first. Returns 'Other' if nothing matches."""
    text = text.lower()
    for kw, cat in KEYWORDS:
        if re.search(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])", text):
            return cat
    return "Other"


# ---------------------------------------------------------------- data model
@dataclass(eq=False)
class Row:
    source: str                 # gpay / phonepe / paytm / bank
    dt: datetime
    name: str                   # canonical counterparty name
    amount: Decimal
    kind: str = "debit"         # debit / credit
    status: str = "success"     # success / failed / pending
    note: str = ""
    intended: str = "Other"     # the category a human would choose
    tags: list = field(default_factory=list)
    label: str = ""             # overrides the counterparty text in app files
    narration: str = ""         # bank rows only
    no_ref: bool = False        # leave the UPI reference blank
    bad: str = ""               # "", "bad_date", "empty_amount", "no_amount", "no_name"
    mirror_of: object = None    # bank copy of an app row, or an exact clone
    mode: str = ""              # for mirrors: exact / noref / clone
    dup_copy: bool = False      # True => should be confirmed as a duplicate (not counted)
    ref: str = ""
    txn_id: str = ""
    bank_ref: str = ""

    @property
    def valid(self):
        return self.bad in ("", "no_name")

    @property
    def counts_as_spending(self):
        return (self.valid and self.kind == "debit" and self.status == "success"
                and not self.dup_copy and self.source != "none")

    @property
    def counts_as_income(self):
        return (self.valid and self.kind == "credit" and self.status == "success"
                and not self.dup_copy)


ROWS = []
H = {}   # handles to planted rows, so we can mirror them into the bank file


def at(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M")


def add(source, when, name, amount, kind="debit", status="success", note="",
        cat="Other", tags=None, **kw):
    row = Row(source, at(when), name, Decimal(str(amount)), kind, status, note, cat,
              list(tags or []), **kw)
    ROWS.append(row)
    return row


# ------------------------------------------------------- merchant name styles
# (Google Pay, PhonePe, Paytm, Bank) - the SAME merchant looks different per source.
VARIANTS = {
    "Swiggy": ("Swiggy", "SWIGGY LIMITED", "Swiggy", "SWIGGY"),
    "Zomato": ("Zomato", "ZOMATO LIMITED", "Zomato Online Order", "ZOMATO"),
    "Amazon": ("Amazon Pay India", "AMAZON SELLER SERVICES", "Amazon India", "AMAZON PAY"),
    "Flipkart": ("Flipkart", "FLIPKART INTERNET PVT LTD", "Flipkart Internet", "FLIPKART PAYMENTS"),
    "Myntra": ("Myntra", "MYNTRA DESIGNS PVT LTD", "Myntra", "MYNTRA DESIGNS"),
    "TANGEDCO Electricity Bill": ("TANGEDCO Electricity Bill", "TANGEDCO ELECTRICITY",
                                  "TANGEDCO", "TANGEDCO ELECTRICITY"),
    "Airtel Prepaid Recharge": ("Airtel Prepaid Recharge", "BHARTI AIRTEL RECHARGE",
                                "Airtel Recharge", "AIRTEL RECHARGE"),
}
SRC_IDX = {"gpay": 0, "phonepe": 1, "paytm": 2, "bank": 3}
BANK_CODES = ["ICIC", "HDFC", "YESB", "UTIB", "SBIN", "TMBL"]


def display(name, source):
    if name in VARIANTS:
        return VARIANTS[name][SRC_IDX[source]]
    return name.upper() if source in ("phonepe", "bank") else name


# --------------------------------------------------------------- unique ids
_used = set()
ALNUM = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def unique(make):
    while True:
        value = make()
        if value not in _used:
            _used.add(value)
            return value


def new_ref():          # 12-digit UPI reference (UTR / RRN)
    return unique(lambda: str(rng.randint(600_000_000_000, 699_999_999_999)))


def new_txn_id(source, dt):
    if source == "gpay":
        return unique(lambda: "CICAg" + "".join(rng.choice(ALNUM) for _ in range(9)))
    if source == "phonepe":
        return unique(lambda: "T" + dt.strftime("%y%m%d%H%M") + f"{rng.randint(0, 99999999):08d}")
    if source == "paytm":    # long NUMBER: spreadsheets and float conversion would corrupt it
        return unique(lambda: dt.strftime("%Y%m%d%H%M%S") + f"{rng.randint(0, 99999):05d}")
    return ""


# ===================================================== 1. PLANTED SCENARIOS
planted = []


def P(*a, **k):
    row = add(*a, **k)
    planted.append(row)
    return row


# ---- bank-only rows: salary, rent, SIP, ATM, interest, insurance
for y, m in [(2026, 9), (2026, 10), (2026, 11), (2026, 12)]:
    ym = f"{y}-{m:02d}"
    P("bank", f"{ym}-01 09:00", "Technova Solutions Pvt Ltd", 72000, "credit",
      narration="NEFT-TECHNOVA SOLUTIONS PVT LTD-SALARY", cat="Income", tags=["Salary"])
    P("bank", f"{ym}-02 10:00", "R Kumar (landlord)", 15000,
      narration="NEFT-HOUSE RENT-R KUMAR", cat="Bills", tags=["Rent"])
    P("bank", f"{ym}-05 08:00", "Nippon India Mutual Fund", 5000,
      narration="ACH D- NIPPON INDIA MF SIP-123456", cat="Other", tags=["SIP"])
P("bank", "2026-09-20 12:00", "ATM", 3000, narration="ATM WDL-ADYAR CHENNAI", tags=["ATM"])
P("bank", "2026-10-24 12:00", "ATM", 2000, narration="ATM WDL-VELACHERY CHENNAI", tags=["ATM"])
P("bank", "2026-11-18 12:00", "ATM", 3000, narration="ATM WDL-ADYAR CHENNAI", tags=["ATM"])
P("bank", "2026-09-30 00:00", "Savings interest", 286, "credit",
  narration="INT.PD:01-07-2026 TO 30-09-2026", cat="Income", tags=["Interest"])
P("bank", "2026-10-15 12:00", "HDFC Life Insurance", 3420,
  narration="ECS-HDFC LIFE INSURANCE-POLICY 8821", cat="Bills", tags=["Insurance"])
P("bank", "2026-10-31 00:00", "Charges waived", 0, narration="CHARGES WAIVED-MIN BAL",
  bad="no_amount", tags=["BAD: bank row with no amount"])

# ---- recurring subscriptions and bills
for d in ["2026-09-05", "2026-10-05", "2026-11-05", "2026-12-05"]:
    P("phonepe", f"{d} 06:00", "Netflix", 649, cat="Entertainment", tags=["RECURRING: Netflix 5th"])
for d in ["2026-09-12", "2026-10-12", "2026-11-12"]:
    P("paytm", f"{d} 07:30", "Spotify", 119, note="Autopay", cat="Entertainment",
      tags=["RECURRING: Spotify 12th"])
for d in ["2026-09-20", "2026-10-20", "2026-11-20"]:
    P("gpay", f"{d} 08:15", "YouTube Premium", 189, note="Subscription", cat="Entertainment",
      tags=["RECURRING: YouTube Premium 20th"])
for d in ["2026-10-28", "2026-11-28"]:
    P("phonepe", f"{d} 09:10", "Disney+ Hotstar", 299, cat="Entertainment",
      tags=["RECURRING (new, only 2 months): Hotstar 28th"])
for d in ["2026-09-09", "2026-10-09", "2026-11-09"]:
    H["airtel" + d[5:7]] = P("phonepe", f"{d} 10:20", "Airtel Prepaid Recharge", 399,
                            cat="Bills", tags=["RECURRING: Airtel 9th"])
for d in ["2026-09-15", "2026-10-15", "2026-11-15"]:
    H["act" + d[5:7]] = P("gpay", f"{d} 11:05", "ACT Fibernet Broadband", 1049,
                         note="Broadband", cat="Bills", tags=["RECURRING: ACT broadband 15th"])
for d, amt in [("2026-09-14", 1240), ("2026-10-13", 1310), ("2026-11-14", 1185)]:
    H["eb" + d[5:7]] = P("gpay", f"{d} 18:40", "TANGEDCO Electricity Bill", amt,
                        note="Electricity", cat="Bills", tags=["RECURRING: Electricity (amount varies)"])
for d in ["2026-09-03", "2026-10-04", "2026-11-03", "2026-12-02"]:
    P("paytm", f"{d} 08:40", "Chennai Metro Rail", 500, note="Card top-up", cat="Travel",
      tags=["RECURRING: Metro card"])

# ---- shopping: normal Sep/Oct, Diwali SPIKE in Nov, one LARGE purchase in Dec
P("gpay", "2026-09-11 19:20", "Myntra", 1499, note="Clothes", cat="Shopping")
P("phonepe", "2026-09-23 21:00", "Amazon", 1248, cat="Shopping")
P("gpay", "2026-10-08 20:10", "Nykaa", 899, note="Cosmetics", cat="Shopping")
H["amz_oct"] = P("phonepe", "2026-10-21 13:30", "Amazon", 1899, cat="Shopping")
H["myntra_nov"] = P("phonepe", "2026-11-02 17:45", "Myntra", 3299, cat="Shopping",
                    tags=["SPIKE: Diwali shopping"])
H["amz_nov"] = P("phonepe", "2026-11-06 14:35", "Amazon", 2799, cat="Shopping",
                 tags=["SPIKE: Diwali shopping"])
P("gpay", "2026-11-07 16:00", "Flipkart", 1999, note="Diwali sale", cat="Shopping",
  tags=["SPIKE: Diwali shopping"])
P("gpay", "2026-11-14 11:15", "Decathlon", 1650, note="Sports", cat="Shopping",
  tags=["SPIKE: Diwali shopping"])
P("gpay", "2026-12-01 11:42", "Amazon", 1499, status="failed", cat="Shopping",
  tags=["FAILED payment - do not count"])
P("gpay", "2026-12-01 11:45", "Amazon", 1499, cat="Shopping",
  tags=["Retry of the failed payment above - counts ONCE"])
H["flipkart_dec"] = P("gpay", "2026-12-03 15:20", "Flipkart", 24999, note="Phone purchase",
                      cat="Shopping", tags=["LARGE transaction"])
P("phonepe", "2026-11-22 12:10", "Amazon", 799, "credit", label="Refund from AMAZON SELLER SERVICES",
  cat="Income", tags=["Refund (credit)"])
P("paytm", "2026-11-19 15:25", "Flipkart", 1299, status="failed", cat="Shopping",
  tags=["FAILED payment - do not count"])

# ---- healthcare: one UNEXPECTED hospital bill
H["hospital"] = P("phonepe", "2026-10-18 16:45", "Apollo Hospitals", 6850, cat="Healthcare",
                  tags=["UNEXPECTED expense"])

# ---- transfers (people)
P("gpay", "2026-09-25 20:00", "Priya Sharma", 2000, note="Transfer", cat="Transfers")
P("paytm", "2026-10-30 19:00", "Priya Sharma", 1500, note="Transfer", cat="Transfers")
H["vikram"] = P("gpay", "2026-11-22 18:30", "Vikram Rao", 9500, note="Bike advance", cat="Transfers",
                tags=["UNUSUAL large transfer; no keyword, so starter rules say Other"])
P("gpay", "2026-12-04 20:15", "Priya Sharma", 2000, note="Transfer", cat="Transfers")
P("gpay", "2026-09-28 21:30", "Karthik S", 1200, "credit", note="Dinner split", cat="Income",
  no_ref=True, tags=["Credit; UPI reference deliberately blank"])
P("paytm", "2026-10-15 10:00", "Priya Sharma", 2000, "credit", note="Transfer", cat="Income")

# ---- education
P("phonepe", "2026-09-14 22:00", "Coursera", 3199, cat="Education")
P("paytm", "2026-10-03 21:15", "Udemy", 499, note="Course", cat="Education")
H["exam"] = P("gpay", "2026-11-25 10:30", "Anna University Exam Fee", 1150, note="Semester fee",
              cat="Education")

# ---- REPEATED payments (different reference numbers - NOT duplicates)
P("paytm", "2026-11-16 20:12", "Zomato", 486, note="Dinner", cat="Food",
  tags=["REPEATED payment: same merchant+amount 3 min apart, different refs"])
P("paytm", "2026-11-16 20:15", "Zomato", 486, note="Dinner", cat="Food",
  tags=["REPEATED payment: same merchant+amount 3 min apart, different refs"])
P("paytm", "2026-11-12 08:05", "Raju Tea Stall", 40, note="Tea", cat="Food",
  tags=["Decoy: two genuine Rs 40 teas, different refs"])
P("paytm", "2026-11-12 08:09", "Raju Tea Stall", 40, note="Tea", cat="Food",
  tags=["Decoy: two genuine Rs 40 teas, different refs"])

# ---- AMBIGUOUS: same food order paid from two apps, different refs
P("gpay", "2026-11-20 21:05", "Swiggy", 349, note="Food order", cat="Food",
  tags=["AMBIGUOUS: same amount/merchant, two apps, different refs (low confidence)"])
P("phonepe", "2026-11-20 21:08", "Swiggy", 349, cat="Food",
  tags=["AMBIGUOUS: same amount/merchant, two apps, different refs (low confidence)"])

# ---- exact duplicate INSIDE one file (same IDs, imported twice by the app)
dup_a = P("phonepe", "2026-11-25 18:20", "Reliance Fresh", 1042, cat="Groceries")
dup_b = P("phonepe", "2026-11-25 18:20", "Reliance Fresh", 1042, cat="Groceries",
          mirror_of=dup_a, mode="clone", dup_copy=True,
          tags=["DUPLICATE inside the same file (identical IDs)"])

# ---- pending + security test + missing data
P("phonepe", "2026-12-06 19:40", "Zomato", 412, status="pending", cat="Food",
  tags=["PENDING payment - do not count yet"])
P("phonepe", "2026-11-27 20:10", "=HYPERLINK(\"http://example.com\",\"Claim reward\")", 250,
  label="=HYPERLINK(\"http://example.com\",\"Claim reward\")", cat="Other",
  tags=["SECURITY: spreadsheet-formula text; must be neutralised"])
P("paytm", "2026-10-27 13:00", "", 150, note="misc", label="", cat="Other", bad="no_name",
  tags=["MISSING merchant name (still importable, flag as incomplete)"])
P("paytm", "2026-11-21 17:00", "Murugan Stores", 0, note="Provisions", cat="Groceries",
  bad="empty_amount", tags=["BAD ROW: empty amount (skip and report)"])
P("paytm", "2026-11-30 12:00", "Zepto", 355, cat="Groceries", bad="bad_date",
  tags=["BAD ROW: impossible date 31-11-2026 (skip and report)"])

# ---- the SAME payment seen in an app AND in the bank statement
PAIRS = []   # (label, app_row, bank_row, explanation)


def mirror(label, app_row, mode, lag=0):
    bank = Row("bank", app_row.dt + timedelta(days=lag), app_row.name, app_row.amount,
               app_row.kind, "success", "", app_row.intended, mirror_of=app_row, mode=mode,
               dup_copy=True, tags=[f"DUPLICATE {label} (bank copy)"])
    app_row.tags.append(f"DUPLICATE {label} (app copy)")
    ROWS.append(bank)
    PAIRS.append((label, app_row, bank, mode, lag))


mirror("A1", H["amz_nov"], "exact")
mirror("A2", H["act11"], "exact")
mirror("A3", H["amz_oct"], "exact")
mirror("A4", H["myntra_nov"], "exact")
mirror("A5", H["flipkart_dec"], "exact")
mirror("B1", H["airtel11"], "exact", lag=1)
mirror("B2", H["hospital"], "exact", lag=1)
mirror("B3", H["vikram"], "exact", lag=1)
mirror("C1", H["eb11"], "noref")
mirror("C2", H["eb10"], "noref")
mirror("C3", H["exam"], "noref")

# ===================================================== 2. DAILY FILLER SPENDING
# name, {source: weight}, category, chance per day, min, max, step, (hour from, to), note, paise?
FILLER = [
    ("Swiggy", {"gpay": 3, "phonepe": 1}, "Food", 0.20, 180, 650, 1, (12, 22), "Food order", True),
    ("Zomato", {"phonepe": 3, "paytm": 1}, "Food", 0.11, 200, 600, 1, (12, 22), "Food order", True),
    ("Raju Tea Stall", {"paytm": 1}, "Food", 0.28, 20, 60, 5, (7, 19), "Tea", False),
    ("Saravana Bhavan", {"gpay": 1}, "Food", 0.09, 150, 340, 10, (12, 21), "Lunch", False),
    ("Starbucks", {"gpay": 1, "paytm": 1}, "Food", 0.04, 280, 520, 5, (10, 20), "Coffee", False),
    ("Third Wave Coffee", {"phonepe": 1}, "Food", 0.04, 220, 380, 5, (9, 18), "Coffee", False),
    ("BigBasket", {"phonepe": 1}, "Groceries", 0.05, 900, 1600, 1, (8, 21), "Weekly order", True),
    ("Blinkit", {"paytm": 2, "gpay": 1}, "Groceries", 0.08, 220, 640, 1, (8, 22), "Quick order", True),
    ("Zepto", {"phonepe": 1, "paytm": 1}, "Groceries", 0.05, 250, 700, 1, (8, 22), "Quick order", True),
    ("DMart", {"gpay": 1}, "Groceries", 0.03, 1200, 2300, 1, (10, 20), "Monthly stock", False),
    ("Murugan Stores", {"gpay": 1, "paytm": 2}, "Groceries", 0.10, 60, 420, 10, (7, 21), "Provisions", False),
    ("Uber", {"gpay": 2, "paytm": 1}, "Travel", 0.14, 90, 330, 1, (7, 22), "Ride", False),
    ("Ola Cabs", {"gpay": 1, "paytm": 1}, "Travel", 0.08, 90, 300, 1, (7, 22), "Ride", False),
    ("Rapido", {"paytm": 1, "phonepe": 1}, "Travel", 0.10, 40, 140, 1, (7, 22), "Bike taxi", False),
    ("Indian Oil Petrol Pump", {"phonepe": 1, "gpay": 1}, "Travel", 0.06, 500, 1200, 100, (7, 20), "Fuel", False),
    ("Apollo Pharmacy", {"phonepe": 2, "gpay": 1}, "Healthcare", 0.05, 180, 750, 1, (9, 21), "Medicines", False),
    ("Tata 1mg", {"phonepe": 1}, "Healthcare", 0.02, 250, 600, 1, (9, 21), "Medicines", False),
    ("BookMyShow", {"gpay": 1, "phonepe": 1}, "Entertainment", 0.03, 300, 900, 10, (12, 21), "Movie", False),
    ("PVR Cinemas", {"gpay": 1}, "Entertainment", 0.02, 400, 800, 10, (12, 21), "Movie", False),
    ("Style Zone Salon", {"gpay": 1}, "Other", 0.03, 250, 700, 10, (10, 19), "Haircut", False),
    ("Ganesh Printers", {"paytm": 1}, "Other", 0.015, 60, 300, 10, (10, 18), "Printouts", False),
]

taken = {(r.name, r.dt.date()) for r in ROWS}      # never double-book a planted merchant+day
day = START
while day <= END:
    for name, weights, cat, chance, lo, hi, step, hours, note, paise in FILLER:
        roll = rng.random()
        if roll >= chance:
            continue
        source = rng.choices(list(weights), weights=list(weights.values()))[0]
        amount = Decimal(rng.randrange(lo, hi + 1, step))
        if paise:
            amount += Decimal(rng.choice(["0.00", "0.00", "0.00", "0.50", "0.25", "0.75"]))
        when = datetime.combine(day, time(rng.randint(*hours), rng.randint(0, 59)))
        if (name, day) in taken:
            continue
        ROWS.append(Row(source, when, name, amount, "debit", "success", note, cat))
    day += timedelta(days=1)

# ===================================================== 3. FINISH: ids, seconds
for r in ROWS:
    if r.mirror_of is None and r.source != "bank" and r.dt.second == 0:
        r.dt = r.dt.replace(second=rng.randint(0, 59))
for r in ROWS:
    if r.source != "bank" and r.mirror_of is None:
        r.txn_id = new_txn_id(r.source, r.dt)
        r.ref = "" if r.no_ref else new_ref()
for r in ROWS:
    if r.mirror_of is not None and r.mode == "clone":           # in-file clone
        r.dt, r.txn_id, r.ref = r.mirror_of.dt, r.mirror_of.txn_id, r.mirror_of.ref
for r in ROWS:
    if r.source == "bank":
        if r.mirror_of is not None:
            r.ref = r.mirror_of.ref
            kind = "DR" if r.kind == "debit" else "CR"
            code = BANK_CODES[sum(map(ord, r.name)) % len(BANK_CODES)]
            ref_part = r.ref if r.mode == "exact" else "-"
            r.narration = f"UPI/{kind}/{ref_part}/{display(r.name, 'bank')}/{code}"
            r.bank_ref = "0000" + r.ref if r.mode == "exact" else ""
        elif r.narration.startswith("NEFT"):
            r.bank_ref = f"NEFT{r.dt:%y%m%d}{rng.randint(10000, 99999)}"
        elif r.narration.startswith("ATM"):
            r.bank_ref = f"ATM{r.dt:%y%m%d}{rng.randint(1000, 9999)}"
        elif r.narration.startswith(("ACH", "ECS")):
            r.bank_ref = f"ACH{r.dt:%y%m%d}{rng.randint(10000, 99999)}"
        else:
            r.bank_ref = ""


# ===================================================== 4. WRITE THE FOUR FILES
def is_whole(x):
    return x == x.to_integral_value()


def indian_group(x):
    whole, frac = f"{x:.2f}".split(".")
    if len(whole) > 3:
        head, tail, parts = whole[:-3], whole[-3:], []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts + [tail])
    return f"{whole}.{frac}"


def person_or_shop(r, source):
    return r.label if r.label or r.bad == "no_name" else display(r.name, source)


def write_csv(filename, header, rows, encoding="utf-8"):
    with open(OUT_DIR / filename, "w", newline="", encoding=encoding) as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def src_rows(source, newest_first=True):
    chosen = [r for r in ROWS if r.source == source]
    return sorted(chosen, key=lambda r: r.dt, reverse=newest_first)


# ---- Google Pay: UTF-8 with BOM, "05 Nov 2026" + "02:35 PM", amounts like "₹1,250.00"
gpay_out = []
for r in src_rows("gpay"):
    amount = f"₹{r.amount:,.0f}" if is_whole(r.amount) else f"₹{r.amount:,.2f}"
    gpay_out.append([
        r.dt.strftime("%d %b %Y"), r.dt.strftime("%I:%M %p"), r.txn_id, r.ref,
        person_or_shop(r, "gpay"), r.note, amount,
        "Paid" if r.kind == "debit" else "Received",
        {"success": "Completed", "failed": "Failed", "pending": "Pending"}[r.status],
    ])
write_csv("gpay_activity.csv",
          ["Date", "Time", "Transaction ID", "UPI Transaction ID",
           "Paid to / Received from", "Note", "Amount (₹)", "Type", "Status"],
          gpay_out, encoding="utf-8-sig")

# ---- PhonePe: one ISO datetime column, plain numbers, DEBIT/CREDIT, no note column
phonepe_out = []
for r in src_rows("phonepe"):
    if r.label:
        details = r.label
    else:
        details = ("Paid to " if r.kind == "debit" else "Received from ") + display(r.name, "phonepe")
    amount = str(int(r.amount)) if is_whole(r.amount) else f"{r.amount:.2f}"
    phonepe_out.append([
        r.dt.strftime("%Y-%m-%d %H:%M:%S"), details, r.txn_id, r.ref,
        r.kind.upper(), amount, r.status.upper(),
    ])
write_csv("phonepe_statement.csv",
          ["Transaction Date", "Transaction Details", "Transaction ID", "UTR No",
           "Type", "Amount", "Status"], phonepe_out)

# ---- Paytm: DD-MM-YYYY, separate time, SIGNED amount (+/-), different column names
paytm_out = []
for r in src_rows("paytm"):
    if r.bad == "no_name":
        details = ""
    else:
        details = ("Paid to " if r.kind == "debit" else "Received from ") + display(r.name, "paytm")
    date_text = "31-11-2026" if r.bad == "bad_date" else r.dt.strftime("%d-%m-%Y")
    if r.bad == "empty_amount":
        amount = ""
    else:
        amount = ("-" if r.kind == "debit" else "+") + f"{r.amount:.2f}"
    paytm_out.append([
        date_text, r.dt.strftime("%H:%M:%S"), details, "Axis Bank - 5678", amount,
        r.ref, r.txn_id, r.note, r.status.upper(),
    ])
write_csv("paytm_statement.csv",
          ["Date", "Time", "Transaction Details", "Other Transaction Details", "Amount",
           "UPI Ref No.", "Order ID", "Remarks", "Status"], paytm_out)

# ---- Bank: oldest first, DD/MM/YYYY, no time, split Withdrawal/Deposit, running balance
bank_out, balance = [], OPENING_BALANCE
for r in sorted(src_rows("bank", newest_first=False), key=lambda r: r.dt.date()):
    withdrawal = deposit = ""
    if r.bad == "no_amount":
        pass
    elif r.kind == "debit":
        balance -= r.amount
        withdrawal = f"{r.amount:.2f}"
    else:
        balance += r.amount
        deposit = f"{r.amount:.2f}"
    d = r.dt.strftime("%d/%m/%Y")
    bank_out.append([d, d, r.narration, r.bank_ref, withdrawal, deposit, indian_group(balance)])
write_csv("bank_statement.csv",
          ["Txn Date", "Value Date", "Narration", "Chq/Ref No.", "Withdrawal Amt.",
           "Deposit Amt.", "Closing Balance"], bank_out)

# ---- A file with column names the app has never seen (tests the fallback mapper)
unknown = [
    ("2026-12-04", "UPI-SWIGGY-FOOD ORDER", "423.00", "", "UNK-" + new_ref()),
    ("2026-12-04", "UPI-ZEPTO MARKETPLACE", "612.00", "", "UNK-" + new_ref()),
    ("2026-12-05", "UPI-UBER INDIA", "198.00", "", "UNK-" + new_ref()),
    ("2026-12-05", "UPI-APOLLO PHARMACY", "540.00", "", "UNK-" + new_ref()),
    ("2026-12-06", "UPI-CASHBACK CREDIT", "", "150.00", "UNK-" + new_ref()),
    ("2026-12-06", "UPI-RAPIDO BIKE TAXI", "85.00", "", "UNK-" + new_ref()),
]
unknown_out = [[datetime.strptime(a, "%Y-%m-%d").strftime("%d-%b-%y"), b, c, d, e]
               for a, b, c, d, e in unknown]
write_csv("unknown_format_export.csv",
          ["Posting Date", "Particulars", "Debit", "Credit", "Reference"], unknown_out)
UNKNOWN_DEBIT = sum(Decimal(c) for _, _, c, _, _ in unknown if c)
UNKNOWN_CREDIT = sum(Decimal(d) for _, _, _, d, _ in unknown if d)


# ===================================================== 5. EXPECTED RESULTS
def search_text(r):
    """The text a categoriser would see for this row in its own file."""
    if r.source == "bank":
        return r.narration
    who = r.label or ("" if r.bad == "no_name" else display(r.name, r.source))
    if r.source == "phonepe":
        return who
    return f"{who} {r.note}"


CATS = ["Food", "Groceries", "Shopping", "Travel", "Entertainment", "Bills",
        "Healthcare", "Education", "Transfers", "Other"]
MONTHS = [(2026, 9), (2026, 10), (2026, 11), (2026, 12)]
mlabel = {(2026, 9): "Sep", (2026, 10): "Oct", (2026, 11): "Nov", (2026, 12): "Dec (1-6)"}

by_intended = defaultdict(Decimal)
by_rules = defaultdict(Decimal)
spend_month, income_month = defaultdict(Decimal), defaultdict(Decimal)
raw_spend_month = defaultdict(Decimal)
count_month = defaultdict(int)
needs_fix = defaultdict(lambda: [0, Decimal(0), ""])
mismatch_bugs = []
for r in ROWS:
    key = (r.dt.year, r.dt.month)
    if r.valid:
        count_month[key] += 1
    if r.valid and r.kind == "debit" and r.status == "success":
        raw_spend_month[key] += r.amount
    if r.counts_as_income:
        income_month[key] += r.amount
    if r.counts_as_spending:
        spend_month[key] += r.amount
        predicted = rule_category(search_text(r))
        by_intended[(key, r.intended)] += r.amount
        by_rules[(key, predicted)] += r.amount
        if predicted != r.intended:
            # intended Other but rules said something else would be a real bug in my data
            if r.source != "bank" and predicted != "Other":
                mismatch_bugs.append((r.name, predicted, r.intended))
            item = needs_fix[(r.name, r.intended)]
            item[0] += 1
            item[1] += r.amount
            item[2] = predicted

assert not mismatch_bugs, mismatch_bugs


def money(x):
    return f"₹{x:,.2f}"


def table_for(data):
    head = "| Category | " + " | ".join(mlabel[m] for m in MONTHS) + " |\n"
    head += "|---|" + "---:|" * len(MONTHS) + "\n"
    lines = []
    for c in CATS:
        vals = [data.get((m, c), Decimal(0)) for m in MONTHS]
        lines.append(f"| {c} | " + " | ".join(money(v) if v else "-" for v in vals) + " |")
    totals = [sum((data.get((m, c), Decimal(0)) for c in CATS), Decimal(0)) for m in MONTHS]
    lines.append("| **Total** | " + " | ".join(f"**{money(t)}**" for t in totals) + " |")
    return head + "\n".join(lines)


def file_stats(source, filename):
    rows = [r for r in ROWS if r.source == source]
    bad = [r for r in rows if not r.valid]
    return (f"| `{filename}` | {len(rows)} | {len(rows) - len([r for r in bad if r.bad != 'no_name'])} "
            f"| {len([r for r in bad if r.bad != 'no_name'])} |")


md = []
md.append("# Sample data: what you should see\n")
md.append("All data is **simulated**. Period: 1 Sep 2026 to 6 Dec 2026. Generated by "
          "`generate_sample_data.py` (fixed seed, so the files never change).\n")
md.append("## Files\n")
md.append("| File | Looks like | Date format | Amount format | Quirk |\n|---|---|---|---|---|")
md.append("| `gpay_activity.csv` | Google Pay | `05 Nov 2026` + `02:35 PM` | `₹1,250.00` text | UTF-8 **with BOM**; `Paid`/`Received`; `Completed`/`Failed`/`Pending` |")
md.append("| `phonepe_statement.csv` | PhonePe | `2026-11-05 14:35:10` | `1250` plain | One combined text column `Paid to ...`; `DEBIT`/`CREDIT`; no note column |")
md.append("| `paytm_statement.csv` | Paytm | `05-11-2026` + separate time | `-1250.00` / `+5000.00` (**sign = direction**) | 19-digit `Order ID` numbers |")
md.append("| `bank_statement.csv` | Bank | `05/11/2026`, no time | Separate `Withdrawal`/`Deposit` columns | Reference is inside the narration; ref column has `0000` + 12 digits; balance uses Indian grouping `1,02,340.50` |")
md.append("| `unknown_format_export.csv` | Unknown | `04-Dec-26` | `Debit` / `Credit` columns | Column names no parser knows (tests the fallback mapper) |\n")

md.append("## Row counts\n")
md.append("| File | Data rows | Importable | Must be skipped & reported |\n|---|---:|---:|---:|")
md.append(file_stats("gpay", "gpay_activity.csv"))
md.append(file_stats("phonepe", "phonepe_statement.csv"))
md.append(file_stats("paytm", "paytm_statement.csv"))
md.append(file_stats("bank", "bank_statement.csv"))
md.append(f"| `unknown_format_export.csv` | {len(unknown)} | {len(unknown)} | 0 |\n")
md.append("Importable counts include failed/pending rows (they are stored but not counted as spending) "
          "and duplicates (stored but flagged).\n")

md.append("## Planted scenarios\n")
md.append("### Cross-source duplicates (same payment in an app AND the bank statement): 11 pairs\n")
md.append("| Pair | Merchant | Amount | App | App date | Bank date | How it matches | Expected confidence |\n|---|---|---:|---|---|---|---|---|")
for label, app, bank, mode, lag in PAIRS:
    how = {"exact": "Same 12-digit reference" + (" (bank posts 1 day later)" if lag else ""),
           "noref": "No reference in bank narration; same amount + same date + merchant name"}[mode]
    conf = "Very high" if mode == "exact" and not lag else ("High" if mode == "exact" else "Medium (suspected)")
    md.append(f"| {label} | {app.name} | {money(app.amount)} | {app.source} | {app.dt:%d %b} | "
              f"{bank.dt:%d %b} | {how} | {conf} |")
md.append("\nThe bank copy is the one treated as the duplicate in the totals below "
          "(whichever file you import second is the one that gets flagged).\n")
md.append("### Other duplicate-related rows\n")
md.append("| What | Details | Expected |\n|---|---|---|")
md.append("| Exact duplicate inside one file | PhonePe, 25 Nov, Reliance Fresh ₹1,042, two identical rows (same Transaction ID and UTR) | Detected on import; second copy flagged |")
md.append("| Ambiguous | 20 Nov, Swiggy ₹349 in Google Pay (21:05) and PhonePe (21:08), different references | **Low** confidence; user decides |")
md.append("| Repeated payment, NOT a duplicate | 16 Nov, Zomato ₹486 twice, 3 minutes apart in Paytm, different references | Not flagged as duplicate; Financial Detective reports as repeated payment |")
md.append("| Decoy | 12 Nov, Raju Tea Stall ₹40 twice in Paytm, different references | Must **not** be flagged as duplicates |")
md.append("| Re-upload test | Import the same file twice | Second import must not double the totals |\n")

md.append("### Financial Detective targets\n")
md.append("| Finding | Where |\n|---|---|")
md.append("| Category spike | **Shopping in Nov: ₹9,747** vs about ₹2,750 in Sep and Oct (Diwali) |")
md.append("| Large transaction | 3 Dec, Flipkart ₹24,999 (Google Pay, also in bank) |")
md.append("| Unexpected expense | 18 Oct, Apollo Hospitals ₹6,850 (usual pharmacy bills are a few hundred) |")
md.append("| Unusual transfer | 22 Nov, Vikram Rao ₹9,500, note \"Bike advance\" |")
md.append("| Recurring, 4 months | Netflix ₹649 (5th), House rent ₹15,000 (2nd), SIP ₹5,000 (5th), Metro card ₹500 |")
md.append("| Recurring, 3 months | Spotify ₹119 (12th), YouTube Premium ₹189 (20th), Airtel ₹399 (9th), ACT broadband ₹1,049 (15th), Electricity (₹1,240 / ₹1,310 / ₹1,185, amount varies) |")
md.append("| Possible new subscription | Disney+ Hotstar ₹299 on 28 Oct and 28 Nov (only 2 occurrences) |")
md.append("| Failed then retried | 1 Dec, Amazon ₹1,499 Failed at 11:42, succeeded at 11:45: counts **once** |")
md.append("| Failed | 19 Nov, Flipkart ₹1,299 (Paytm): not counted |")
md.append("| Pending | 6 Dec, Zomato ₹412 (PhonePe): not counted |\n")

md.append("### Bad or risky rows (the importer must handle these safely)\n")
md.append("| File | Row | Expected behaviour |\n|---|---|---|")
md.append("| `paytm_statement.csv` | `31-11-2026` (a date that does not exist), Zepto ₹355 | Skip, list in the preview as an error |")
md.append("| `paytm_statement.csv` | Murugan Stores, empty Amount | Skip, list as an error |")
md.append("| `paytm_statement.csv` | 27 Oct, ₹150, blank `Transaction Details` | Import, warn \"merchant missing\" |")
md.append("| `bank_statement.csv` | 31 Oct, \"CHARGES WAIVED\", no amount | Skip, list as an error |")
md.append("| `gpay_activity.csv` | 28 Sep, Karthik S, blank UPI Transaction ID | Import, warn \"reference missing\" |")
md.append("| `phonepe_statement.csv` | 27 Nov, ₹250, details cell starts with `=HYPERLINK(...)` | Import, but neutralise the formula text so a spreadsheet can never run it |\n")

md.append("## Expected totals\n")
md.append("These count only **successful debits**, and treat the 12 duplicate copies as confirmed duplicates "
          "(11 bank copies + 1 repeated PhonePe row). Failed, pending and skipped rows are excluded.\n")
md.append("### Spending by category: what a human would choose (after you correct the merchants listed below)\n")
md.append(table_for(by_intended) + "\n")
md.append("### Spending by category: what the starter rules produce BEFORE any correction\n")
md.append(table_for(by_rules) + "\n")
md.append("### Merchants the starter rules do not recognise (good for the \"correct a category\" demo)\n")
md.append("| Merchant | Correct category | Rows | Total | Starter rules say |\n|---|---|---:|---:|---|")
for (name, intended), (n, total, predicted) in sorted(needs_fix.items(), key=lambda kv: -kv[1][1]):
    md.append(f"| {name or '(blank)'} | {intended} | {n} | {money(total)} | {predicted} |")
md.append("")
md.append("### Income, spending and counts per month\n")
md.append("| | " + " | ".join(mlabel[m] for m in MONTHS) + " |\n|---|" + "---:|" * len(MONTHS))
md.append("| Income (credits) | " + " | ".join(money(income_month[m]) for m in MONTHS) + " |")
md.append("| Spending, duplicates removed | " + " | ".join(money(spend_month[m]) for m in MONTHS) + " |")
md.append("| Spending, if duplicates were NOT removed | " + " | ".join(money(raw_spend_month[m]) for m in MONTHS) + " |")
md.append("| Valid records in files | " + " | ".join(str(count_month[m]) for m in MONTHS) + " |\n")
md.append(f"`unknown_format_export.csv` (optional, import last) adds {money(UNKNOWN_DEBIT)} of spending and "
          f"{money(UNKNOWN_CREDIT)} of income in December, with no overlaps.\n")

md.append("## Rule traps to remember for the Categorisation Agent (Stage 5)\n")
md.append("1. **Whole-word matching.** The keyword `ola` is also inside words like *Kolathur* or *Cola*. "
          "Match whole words only, or ordinary shops will land in Travel.\n"
          "2. **Longest keyword wins.** The bank narration `NEFT-HOUSE RENT-R KUMAR` matches both `neft` "
          "(Transfers) and `house rent` (Bills). The longer, more specific keyword must win: Bills.\n"
          "3. **Look at the right text.** PhonePe has only `Paid to ...`; Google Pay and Paytm also have a "
          "note/remark; the bank has only the narration.\n")

(OUT_DIR / "EXPECTED_RESULTS.md").write_text("\n".join(md), encoding="utf-8")

# ===================================================== 6. CONSOLE SUMMARY
print("Sample data written to", OUT_DIR)
for src, fn in [("gpay", "gpay_activity.csv"), ("phonepe", "phonepe_statement.csv"),
                ("paytm", "paytm_statement.csv"), ("bank", "bank_statement.csv")]:
    print(f"  {fn:<26} {len([r for r in ROWS if r.source == src]):>4} rows")
print(f"  {'unknown_format_export.csv':<26} {len(unknown):>4} rows")
print("  EXPECTED_RESULTS.md        written")
