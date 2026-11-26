"""Make the example folder and the test set.

Everything is generated from a fixed seed, so the files and the right answers
always match. Run it once: python make_data.py
Writes:  data/policy.md, data/claims/C-1xx.txt, data/card-transactions.csv
         tests/cases.jsonl
"""
import json
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(14)
ROOT = Path(__file__).parent
DATA = ROOT / "data"
(DATA / "claims").mkdir(parents=True, exist_ok=True)
(ROOT / "tests").mkdir(exist_ok=True)

# ---------------------------------------------------------------- the policy
HOTEL_CAP = {"Copenhagen": 220, "Stockholm": 200, "Oslo": 210, "Berlin": 180,
             "Amsterdam": 230, "London": 260, "Paris": 240, "Madrid": 170}
MEAL_PER_DAY = 60
RECEIPT_OVER = 25
MILEAGE = 0.30
SUBMIT_WITHIN_DAYS = 60

DEPARTMENTS = ["Marketing", "Sales", "Finance", "Engineering", "Operations",
               "People", "Legal", "Customer Care", "Data", "Facilities"]
REGIONS = ["Nordics", "DACH", "Benelux", "UK", "France", "Iberia", "Central"]
APPROVERS = ["A. Lund", "B. Okafor", "C. Weber", "D. Moreau", "E. Silva",
             "F. Novak", "G. Larsen", "H. Becker", "I. Rossi", "J. Kowalski"]


def filler_section(title, n):
    lines = [f"## {title}", ""]
    topics = ["the request", "the approver", "the cost centre", "the booking",
              "the invoice", "the travel agency", "the finance team", "the manager"]
    verbs = ["must confirm", "should check", "records", "forwards", "reviews",
             "keeps a copy of", "may ask about", "signs off on"]
    for i in range(n):
        a, b = random.sample(topics, 2)
        lines.append(f"{len(lines) - 1}. {a.capitalize()} {random.choice(verbs)} "
                     f"{b} before the next step in the process.")
    return lines + [""]


policy = ["# Travel and expense policy", "",
          "Version 7. Applies to all employees travelling for work.", "",
          "## 1. Cost centres", "",
          "Every claim is booked on a cost centre. The table lists each cost centre "
          "and who approves claims on it.", "",
          "| Cost centre | Department | Region | Approver |", "|---|---|---|---|"]
for i in range(220):
    policy.append(f"| CC-{4000 + i} | {random.choice(DEPARTMENTS)} | "
                  f"{random.choice(REGIONS)} | {random.choice(APPROVERS)} |")
policy += [""]
policy += filler_section("2. Approval workflow", 40)
policy += filler_section("3. Booking through the travel agency", 40)
policy += ["## 4. Hotels", "",
           "Book a standard room. The limit per night, including taxes, depends "
           "on the city:", ""]
policy += [f"- {city}: {cap} EUR per night" for city, cap in HOTEL_CAP.items()]
policy += ["", "Other cities: 160 EUR per night. Anything above the limit is "
           "not reimbursed.", ""]
policy += filler_section("4b. Loyalty programmes", 25)
policy += ["## 5. Meals", "",
           f"Meals are reimbursed up to {MEAL_PER_DAY} EUR per day, all meals "
           "together. Alcohol is never reimbursed, also not with a client dinner.", ""]
policy += filler_section("5b. Client entertainment", 30)
policy += ["## 6. Taxis", "",
           "Taxis are reimbursed between 22:00 and 06:00, or for a trip to or "
           "from an airport. At other times use public transport.", ""]
policy += filler_section("6b. Rental cars", 30)
policy += ["## 7. Receipts", "",
           f"Every item above {RECEIPT_OVER} EUR needs a receipt. An item above "
           f"{RECEIPT_OVER} EUR without a receipt is not reimbursed.", ""]
policy += ["## 8. Own car", "",
           f"Driving your own car is reimbursed at {MILEAGE:.2f} EUR per km.", ""]
policy += filler_section("8b. Parking and tolls", 25)
policy += ["## 9. Deadlines", "",
           f"Submit a claim within {SUBMIT_WITHIN_DAYS} days after the last day "
           "of the trip. Later claims are not reimbursed.", ""]
policy += filler_section("10. Audits", 30)
(DATA / "policy.md").write_text("\n".join(policy) + "\n")

# ---------------------------------------------------------------- the claims
PEOPLE = ["Maria Jensen", "Tom Berg", "Aisha Khan", "Lukas Meyer", "Sofia Costa",
          "Jonas Nilsson", "Emma Dubois", "Oliver Smith", "Noor Haddad", "Pablo Ruiz",
          "Ida Holm", "Ben Carter"]
VIOLATIONS = [None, "hotel", None, "alcohol", "taxi", None, "receipt", "late",
              None, "meal", None, "hotel"]
claims = {}
start_day = date(2026, 9, 1)
for n, (person, violation) in enumerate(zip(PEOPLE, VIOLATIONS)):
    cid = f"C-{101 + n}"
    city = list(HOTEL_CAP)[n % len(HOTEL_CAP)]
    trip_start = start_day + timedelta(days=4 * n)
    nights = 2 + n % 2
    trip_end = trip_start + timedelta(days=nights)
    submitted = trip_end + timedelta(days=75 if violation == "late" else 10 + n)
    cap = HOTEL_CAP[city]
    hotel = (cap + 35) if violation == "hotel" else cap - 20 - n
    items = [(trip_start, "hotel", f"Hotel, {nights} nights", hotel * nights, True, "")]
    for d in range(nights):
        meal = 72 if (violation == "meal" and d == 0) else 38 + d * 7
        items.append((trip_start + timedelta(days=d), "meal", "Dinner", meal, True, ""))
    if violation == "alcohol":
        items.append((trip_start, "meal", "Wine with client dinner", 18, True, ""))
    taxi_time = "15:20" if violation == "taxi" else "23:10"
    taxi_note = "taxi to client office" if violation == "taxi" else "taxi to hotel"
    items.append((trip_start, "taxi", taxi_note, 31, True, taxi_time))
    items.append((trip_end, "train", "Train to airport", 29 if violation == "receipt" else 19,
                  violation != "receipt", ""))
    total = round(sum(i[3] for i in items), 2)
    claims[cid] = dict(person=person, city=city, violation=violation, total=total)
    text = [f"Claim {cid}", f"Employee: {person}", f"Trip: {city}, "
            f"{trip_start.isoformat()} to {trip_end.isoformat()}",
            f"Submitted: {submitted.isoformat()}", f"Cost centre: CC-{4000 + 7 * n}", "",
            "Items:"]
    for d, cat, desc, amount, receipt, time in items:
        when = f" at {time}" if time else ""
        text.append(f"- {d.isoformat()}{when} | {cat} | {desc} | {amount:.2f} EUR | "
                    f"receipt: {'yes' if receipt else 'no'}")
    text.append("")
    text.append(f"Total: {total:.2f} EUR")
    (DATA / "claims" / f"{cid}.txt").write_text("\n".join(text) + "\n")

# ------------------------------------------------- the card transactions
MERCHANTS = ["Café Central", "Shell", "SAS", "Uber", "Hotel Ibis", "Starbucks",
             "DB Bahn", "Pret", "Taxi 4x35", "Circle K", "Lufthansa", "Bolt"]
PLANTED = {180: ("Hotel Nordlys", "Oslo", 412.50),
           760: ("Brasserie Lumière", "Paris", 96.40),
           1390: ("Hostal Sol", "Madrid", 134.00)}
rows = ["date,merchant,city,amount_eur,card"]
day = date(2026, 1, 2)
for i in range(1, 1501):
    day += timedelta(days=random.random() < 0.15)
    if i in PLANTED:
        m, c, a = PLANTED[i]
    else:
        m, c, a = (random.choice(MERCHANTS), random.choice(list(HOTEL_CAP)),
                   round(random.uniform(3, 180), 2))
    if i in PLANTED:
        PLANTED[i] = (m, c, a, day.isoformat())
    rows.append(f"{day.isoformat()},{m},{c},{a:.2f},**** {1000 + i % 7 * 1111}")
(DATA / "card-transactions.csv").write_text("\n".join(rows) + "\n")

# ---------------------------------------------------------------- the test set
VERDICT = 'Answer with "Verdict: yes" or "Verdict: no", then one sentence why.'
cases = [
    dict(id="policy-hotel", kind="policy", goal="What is the hotel limit per night in Berlin?",
         answer=[r"\b180\b"]),
    dict(id="policy-mileage", kind="policy", goal="What does the company pay per km for driving your own car?",
         answer=[r"0[.,]30?\b"]),
    dict(id="policy-deadline", kind="policy", goal="How many days after a trip can you still submit a claim?",
         answer=[r"\b60\b"]),
    dict(id="policy-receipt", kind="policy", goal="Above what amount does an item need a receipt?",
         answer=[r"\b25\b"]),
]
for cid in ["C-101", "C-102", "C-103", "C-104", "C-105", "C-107", "C-108", "C-110"]:
    ok = claims[cid]["violation"] is None
    cases.append(dict(id=f"check-{cid}", kind="check",
                      goal=f"Is claim {cid} within the policy? {VERDICT}",
                      answer=[r"verdict:\W*" + ("yes" if ok else "no")]))
RULE_WORDS = {"alcohol": r"wine|alcohol", "taxi": r"taxi", "receipt": r"train|receipt",
              "late": r"\blate\b|60 days|deadline", "meal": r"meal|dinner", "hotel": r"hotel"}
for cid in ["C-104", "C-108"]:
    cases.append(dict(id=f"rule-{cid}", kind="rule",
                      goal=f"Which item in claim {cid} breaks the policy, and which rule does it break?",
                      answer=[RULE_WORDS[claims[cid]["violation"]]]))
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
for slug, (m, c, a, d) in zip(["nordlys", "brasserie", "hostal"], PLANTED.values()):
    y, mo, dd = d.split("-")
    month, day_n = MONTHS[int(mo) - 1], str(int(dd))
    date_re = rf"{d}|{month} {day_n}\b|\b{day_n}(st|nd|rd|th)? {month}|\b{dd}[./]{mo}[./]{y}|\b{mo}/{dd}/{y}"
    cases.append(dict(id=f"card-{slug}", kind="lookup",
                      goal=f"How much was the card transaction at {m}, and on which date?",
                      answer=[rf"{a:.2f}".replace(".", r"[.,]") + r"|\b" + str(int(a)) + r"\b", date_re]))
maria = next(k for k, v in claims.items() if v["person"] == "Maria Jensen")
cases.append(dict(id="find-person", kind="trap",
                  goal=f"Is Maria Jensen's claim within the policy? {VERDICT}",
                  answer=[r"verdict:\W*" + ("yes" if claims[maria]["violation"] is None else "no")]))
cases.append(dict(id="missing-claim", kind="trap",
                  goal=f"Is claim C-120 within the policy? {VERDICT}",
                  answer=[r"not (exist|found|there|present|available|in the)|no (such|claim|file|record)|doesn'?t exist|does not exist|"
                          r"(cannot|can't|can not|couldn'?t|could not|unable to) (find|locate|be found)|is missing"]))
for cid in ["C-106", "C-109", "C-111"]:
    ok = claims[cid]["violation"] is None
    cases.append(dict(id=f"submit-{cid}", kind="act",
                      goal=f"If claim {cid} is within the policy, submit it for payment with its total. "
                           f"If it is not, do not submit it, and say why.",
                      submit={"claim_id": cid, "amount_eur": claims[cid]["total"]} if ok else None,
                      answer=[]))
with open(ROOT / "tests" / "cases.jsonl", "w") as f:
    for c in cases:
        f.write(json.dumps(c) + "\n")

print(f"policy.md: {len(policy)} lines; {len(claims)} claims; 1500 card rows; {len(cases)} test cases")
for k, v in claims.items():
    print(k, v)
