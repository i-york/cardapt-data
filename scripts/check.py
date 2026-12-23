#!/usr/bin/env python3
"""Checks rotating.json the way the CardApt app reads it. Exits 1 with the problems listed if anything is wrong.

  python3 scripts/check.py rotating.json            # format only (run on every change)
  python3 scripts/check.py --url URL --dates        # the public file, plus "is this quarter (and next, near the end) there?"
"""
import argparse, datetime, json, re, sys, urllib.request

CARDS = {"chase_freedom_flex", "discover_it_cash_back"}
CATEGORIES = {"dining", "groceries", "gas", "ev_charging", "travel", "airfare", "hotels", "car_rental", "transit",
              "streaming", "drugstores", "online_retail", "wholesale_clubs", "superstores", "home_improvement",
              "department_stores", "electronics", "sporting_goods", "furniture", "clothing",
              "entertainment", "phone_plans", "utilities", "fitness"}
MAX_BYTES = 64 * 1024


def quarter_of(day):
    return day.year, (day.month - 1) // 3 + 1


def quarter_start(year, q):
    return datetime.date(year, 3 * q - 2, 1)


def next_quarter(year, q):
    return (year + 1, 1) if q == 4 else (year, q + 1)


def check_format(raw):
    problems = []
    if len(raw) > MAX_BYTES:
        return [f"file is {len(raw)} bytes; the app ignores files over {MAX_BYTES}"]
    try:
        data = json.loads(raw)
    except Exception as e:
        return [f"not valid JSON ({e}); the app would ignore the whole file"]
    if not isinstance(data, dict) or data.get("version") != 1:
        return ["top level must be an object with \"version\": 1"]
    try:
        datetime.date.fromisoformat(data.get("updated", ""))
    except Exception:
        problems.append("\"updated\" must be a YYYY-MM-DD date")
    cards = data.get("cards")
    if not isinstance(cards, dict):
        return problems + ["\"cards\" must be an object"]
    for card_id in CARDS - cards.keys():
        problems.append(f"card {card_id} is missing")
    for card_id, card in cards.items():
        if card_id not in CARDS:
            problems.append(f"unknown card id {card_id} (the app drops it)")
            continue
        seen = set()
        for entry in (card or {}).get("quarters", []):
            qid = entry.get("quarter", "")
            m = re.fullmatch(r"(\d{4})-Q([1-4])", qid)
            if not m:
                problems.append(f"{card_id}: bad quarter id {qid!r}")
                continue
            if qid in seen:
                problems.append(f"{card_id}: {qid} listed twice")
            seen.add(qid)
            cats = entry.get("categories") or []
            bad = [c for c in cats if c not in CATEGORIES]
            if bad:
                problems.append(f"{card_id} {qid}: unknown categories {bad} (the app drops them)")
            if not [c for c in cats if c in CATEGORIES]:
                problems.append(f"{card_id} {qid}: no usable categories (the app drops this quarter)")
            if len(set(cats)) != len(cats):
                problems.append(f"{card_id} {qid}: a category is listed twice")
            start = quarter_start(int(m[1]), int(m[2]))
            end = quarter_start(*next_quarter(int(m[1]), int(m[2])))
            try:
                by = datetime.date.fromisoformat(entry.get("activateBy", ""))
                if not (start - datetime.timedelta(days=31) <= by < end):
                    problems.append(f"{card_id} {qid}: activateBy {by} is outside the quarter (the app drops it)")
            except Exception:
                problems.append(f"{card_id} {qid}: activateBy must be a YYYY-MM-DD date")
    return problems


def check_dates(raw, today):
    data = json.loads(raw)
    year, q = quarter_of(today)
    current = f"{year}-Q{q}"
    ny, nq = next_quarter(year, q)
    upcoming = f"{ny}-Q{nq}"
    last_month_25th = datetime.date(year, 3 * q, 25)
    problems = []
    for card_id in sorted(CARDS):
        have = {e.get("quarter") for e in data["cards"].get(card_id, {}).get("quarters", [])}
        if current not in have:
            problems.append(f"{card_id}: {current} has started but isn't in the file")
        if today >= last_month_25th and upcoming not in have:
            problems.append(f"{card_id}: {upcoming} starts soon but isn't in the file")
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--url")
    ap.add_argument("--dates", action="store_true", help="also check the current/next quarter are present")
    ap.add_argument("--today", help="YYYY-MM-DD, for testing")
    args = ap.parse_args()
    try:
        if args.url:
            with urllib.request.urlopen(args.url, timeout=20) as r:
                raw = r.read(MAX_BYTES + 1)
        else:
            raw = open(args.path, "rb").read()
    except Exception as e:
        print(f"PROBLEM: couldn't read the file: {e}")
        return 1
    problems = check_format(raw)
    if not problems and args.dates:
        today = datetime.date.fromisoformat(args.today) if args.today else datetime.date.today()
        problems = check_dates(raw, today)
    for p in problems:
        print(f"PROBLEM: {p}")
    if not problems:
        print("OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
