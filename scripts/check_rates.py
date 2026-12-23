#!/usr/bin/env python3
"""Checks rates.json the way the CardApt app reads it, and more strictly. Exits 1 with the problems listed if anything is wrong.

  python3 scripts/check_rates.py rates.json                          # format and limits
  python3 scripts/check_rates.py rates.json --previous OLD.json      # plus: does the change look like a mistake?
  python3 scripts/check_rates.py rates.json --fresh                  # plus: was every card checked in the last 35 days?
  python3 scripts/check_rates.py --url URL [--fresh]                 # the public file the app downloads
"""
import argparse, datetime, json, re, sys, urllib.parse, urllib.request, zoneinfo
from pathlib import Path

REFERENCE = json.loads((Path(__file__).resolve().parent.parent / "rates-reference.json").read_text(encoding="utf-8"))
CATEGORIES, CONDITIONS = set(REFERENCE["categories"]), set(REFERENCE["conditions"])
MERCHANTS, CARDS = set(REFERENCE["merchants"]), REFERENCE["cards"]
PERIODS = {"year", "quarter", "month", "billing_cycle"}
DOMAINS = ("americanexpress.com", "chase.com", "citi.com", "capitalone.com", "discover.com", "bankofamerica.com", "usbank.com",
           "wellsfargo.com", "apple.com", "thankyou.com")
MAX_BYTES, MAX_RATE, MAX_FEE, MAX_TEXT = 128 * 1024, 20, 2000, 300
FRESH_DAYS = 35
# Cards whose bank no longer publishes their rates, so they can't be rechecked. They keep their last known rates.
UNPUBLISHED = {"citi_custom_cash"}  # Closed to new applicants May 28, 2026 (citi.com).
MAX_CHANGED_CARDS = 8

TOP = {"annualFee", "baseRate", "baseRateConditions", "categoryRates", "merchantRates", "portalRates", "choices", "firstYear",
       "subtitle", "note", "sourceURL", "extraSourceURLs", "checkedOn"}
REQUIRED = {"annualFee", "baseRate", "categoryRates", "merchantRates", "portalRates", "choices", "sourceURL", "checkedOn"}
KEYS = {
    "categoryRates": {"category", "rate", "conditions", "cap", "note", "verified"},
    "merchantRates": {"merchants", "rate", "conditions", "cap", "note", "verified", "onOffers", "minPurchase"},
    "portalRates": {"portal", "categories", "rate", "note", "verified"},
    "choices": {"id", "mode", "rate", "pick", "options", "defaultPick", "cap", "note"},
}
NEEDED = {
    "categoryRates": {"category", "rate"}, "merchantRates": {"merchants", "rate"}, "portalRates": {"portal", "categories", "rate"},
    "choices": {"id", "mode", "rate", "pick", "options", "defaultPick"},
}


def new_york_today():
    return datetime.datetime.now(zoneinfo.ZoneInfo("America/New_York")).date().isoformat()


def is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def is_date(x):
    try:
        return isinstance(x, str) and bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", x)) and bool(datetime.date.fromisoformat(x))
    except ValueError:
        return False


def check_card(card_id, card, today):
    found = []
    say = lambda text: found.append(f"{card_id}: {text}")
    if not isinstance(card, dict):
        return [f"{card_id}: must be an object"]
    if card.keys() - TOP:
        say(f"unknown fields {sorted(card.keys() - TOP)}")
    if REQUIRED - card.keys():
        return found + [f"{card_id}: missing {sorted(REQUIRED - card.keys())}"]
    choice_ids = {c.get("id") for c in card["choices"] if isinstance(c, dict)}

    def rate(value, where):
        if not is_number(value) or not 0 < value <= MAX_RATE:
            say(f"{where}: rate {value!r} must be above 0 and at most {MAX_RATE}")

    def text(value, where):
        if value is not None and (not isinstance(value, str) or not value or len(value) > MAX_TEXT):
            say(f"{where}: must be text of 1 to {MAX_TEXT} characters")

    def subset(values, allowed, where):
        if not isinstance(values, list) or not values or [v for v in values if v not in allowed]:
            say(f"{where}: {values!r} must be a non-empty list of known ids")

    if not is_number(card["annualFee"]) or not 0 <= card["annualFee"] <= MAX_FEE:
        say(f"annualFee {card['annualFee']!r} is out of range")
    rate(card["baseRate"], "baseRate")
    if "baseRateConditions" in card:
        subset(card["baseRateConditions"], CONDITIONS, "baseRateConditions")
    text(card.get("subtitle"), "subtitle")
    text(card.get("note"), "note")
    for kind in KEYS:
        if not isinstance(card[kind], list):
            say(f"{kind} must be a list")
            continue
        for index, entry in enumerate(card[kind]):
            where = f"{kind}[{index}]"
            if not isinstance(entry, dict) or NEEDED[kind] - entry.keys() or entry.keys() - KEYS[kind]:
                say(f"{where}: needs {sorted(NEEDED[kind])} and only fields from {sorted(KEYS[kind])}")
                continue
            rate(entry["rate"], where)
            text(entry.get("note"), f"{where} note")
            if "conditions" in entry:
                subset(entry["conditions"], CONDITIONS, f"{where} conditions")
            for flag in ("verified", "onOffers"):
                if flag in entry and not isinstance(entry[flag], bool):
                    say(f"{where}: {flag} must be true or false")
            if kind == "categoryRates":
                subset([entry["category"]], CATEGORIES, f"{where} category")
            if kind == "merchantRates":
                subset(entry["merchants"], MERCHANTS, f"{where} merchants")
                if "minPurchase" in entry and (not is_number(entry["minPurchase"]) or entry["minPurchase"] <= 0 or not entry.get("note")):
                    say(f"{where}: minPurchase must be above 0, with a note saying what the rate covers")
            if kind == "portalRates":
                text(entry["portal"], f"{where} portal")
                subset(entry["categories"], CATEGORIES, f"{where} categories")
            if kind == "choices":
                if entry["mode"] not in ("user_choice", "auto_top_category"):
                    say(f"{where}: unknown mode")
                subset(entry["options"], CATEGORIES, f"{where} options")
                if entry["defaultPick"]:
                    subset(entry["defaultPick"], set(entry["options"]), f"{where} defaultPick")
                if type(entry["pick"]) is not int or not 1 <= entry["pick"] <= len(entry["options"]):
                    say(f"{where}: pick is out of range")
            cap = entry.get("cap")
            if cap is not None:
                if not isinstance(cap, dict) or {"amount", "period", "rateAfter"} - cap.keys() or cap.keys() - {"amount", "period", "rateAfter", "sharedWith"}:
                    say(f"{where}: cap needs amount, period, rateAfter (and optionally sharedWith)")
                else:
                    if not is_number(cap["amount"]) or cap["amount"] <= 0 or cap["period"] not in PERIODS:
                        say(f"{where}: bad cap amount or period")
                    if not is_number(cap["rateAfter"]) or not is_number(entry["rate"]) or not 0 <= cap["rateAfter"] <= entry["rate"]:
                        say(f"{where}: rateAfter must be between 0 and the rate")
                    if "sharedWith" in cap:
                        subset(cap["sharedWith"], CATEGORIES | {f"choice:{c}" for c in choice_ids}, f"{where} sharedWith")
    categories = [e.get("category") for e in card["categoryRates"] if isinstance(e, dict)]
    if len(set(categories)) != len(categories):
        say("a category is listed twice")
    if [c.get("id") for c in card["choices"] if isinstance(c, dict)] != CARDS[card_id]["choices"]:
        say(f"choices must be exactly {CARDS[card_id]['choices']} (the user's picks refer to them; a new one needs an app update)")
    bonus = card.get("firstYear")
    if bonus is not None:
        if not isinstance(bonus, dict) or bonus.keys() - {"payout", "days", "rate", "choiceId", "openedFrom", "openedThrough", "limit"}:
            say("firstYear has unknown fields")
        else:
            if type(bonus.get("days")) is not int or not 1 <= bonus["days"] <= 1100:
                say("firstYear: days must be a whole number from 1")
            if "limit" in bonus and (not is_number(bonus["limit"]) or bonus["limit"] <= 0):
                say("firstYear: limit must be above 0")
            for key in ("openedFrom", "openedThrough"):
                if key in bonus and not is_date(bonus[key]):
                    say(f"firstYear: {key} must be a date")
            if bonus.get("payout") == "as_you_go":
                standard = card["baseRate"]
                if "choiceId" in bonus:
                    standard = next((c.get("rate") for c in card["choices"] if c.get("id") == bonus["choiceId"]), None)
                rate(bonus.get("rate"), "firstYear")
                if not is_number(standard) or not is_number(bonus.get("rate")) or bonus["rate"] <= standard:
                    say("firstYear: the rate must beat the standard rate it replaces")
            elif bonus.get("payout") == "year_end":
                if "first year" not in (card.get("note") or ""):
                    say("firstYear: a year-end match must be said in the note, with the words \"first year\"")
            else:
                say("firstYear: payout must be as_you_go or year_end")
    extra = card.get("extraSourceURLs", [])
    for url in [card["sourceURL"]] + (extra if isinstance(extra, list) else [None]):
        host = urllib.parse.urlparse(url).netloc.lower() if isinstance(url, str) and url.startswith("https://") else ""
        if not any(host == d or host.endswith("." + d) for d in DOMAINS):
            say(f"{url!r} is not an https page on a bank's own site")
    if not is_date(card["checkedOn"]) or card["checkedOn"] > (today + datetime.timedelta(days=1)).isoformat():
        say("checkedOn must be a date, not in the future")
    return found


def check_format(raw, today):
    if len(raw) > MAX_BYTES:
        return [f"file is {len(raw)} bytes; the app ignores files over {MAX_BYTES}"]
    try:
        data = json.loads(raw)
    except Exception as e:
        return [f"not valid JSON ({e}); the app would ignore the whole file"]
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("cards"), dict):
        return ["top level must be an object with \"version\": 1 and \"cards\""]
    problems = []
    if not is_date(data.get("updated")) or data["updated"] > (today + datetime.timedelta(days=1)).isoformat():
        problems.append("\"updated\" must be a date, not in the future")
    problems += [f"card {c} is missing" for c in CARDS.keys() - data["cards"].keys()]
    for card_id, card in data["cards"].items():
        if card_id not in CARDS:
            problems.append(f"unknown card id {card_id}")
            continue
        try:
            problems += check_card(card_id, card, today)
        except Exception as e:
            problems.append(f"{card_id}: wrongly built ({type(e).__name__}: {e})")
    return problems


def rate_map(card):
    """Every rate in the card by what it applies to."""
    rates = {"base": card["baseRate"]}
    for e in card["categoryRates"]:
        rates[f"category {e['category']}"] = e["rate"]
    for e in card["merchantRates"]:
        rates.update({f"merchant {m}": e["rate"] for m in e["merchants"]})
    for e in card["portalRates"]:
        rates.update({f"portal {e['portal']} {c}": e["rate"] for c in e["categories"]})
    for e in card["choices"]:
        rates[f"choice {e['id']}"] = e["rate"]
    return rates


def check_change(new, old):
    """Changes that are more likely a misread page than a bank's decision."""
    problems, changed = [], 0
    for card_id, before in old["cards"].items():
        after = new["cards"].get(card_id)
        if after is None:
            continue
        a, b = rate_map(before), rate_map(after)
        changed += a != b
        for key in a.keys() & b.keys():
            if b[key] > 2 * a[key] or b[key] < a[key] / 2:
                problems.append(f"{card_id} {key}: {a[key]} -> {b[key]} is more than double or less than half")
        lost = a.keys() - b.keys()
        if len(lost) > 2 and len(lost) > len(a) / 2:
            problems.append(f"{card_id}: more than half of its rates disappeared {sorted(lost)}")
    if changed > MAX_CHANGED_CARDS:
        problems.append(f"{changed} cards changed rates at once (limit {MAX_CHANGED_CARDS})")
    if new["updated"] < old["updated"]:
        problems.append("\"updated\" went backwards; the app would ignore the file")
    if new["cards"] != old["cards"] and new["updated"] == old["updated"] and new["updated"] < new_york_today():
        problems.append("the cards changed but \"updated\" didn't")
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--url")
    ap.add_argument("--previous", help="the file before the change")
    ap.add_argument("--fresh", action="store_true", help=f"also check every card was checked in the last {FRESH_DAYS} days")
    ap.add_argument("--today", help="YYYY-MM-DD, for testing")
    args = ap.parse_args()
    today = datetime.date.fromisoformat(args.today) if args.today else datetime.date.today()
    try:
        if args.url:
            with urllib.request.urlopen(args.url, timeout=20) as r:
                raw = r.read(MAX_BYTES + 1)
        else:
            raw = open(args.path, "rb").read()
        previous = json.loads(open(args.previous, "rb").read()) if args.previous else None
    except Exception as e:
        print(f"PROBLEM: couldn't read the file: {e}")
        return 1
    problems = check_format(raw, today)
    if not problems and previous:
        problems += check_change(json.loads(raw), previous)
    if not problems and args.fresh:
        limit = (today - datetime.timedelta(days=FRESH_DAYS)).isoformat()
        stale = [f"{i} ({c['checkedOn']})" for i, c in json.loads(raw)["cards"].items() if c["checkedOn"] < limit and i not in UNPUBLISHED]
        if stale:
            problems.append(f"not checked in the last {FRESH_DAYS} days: {', '.join(stale)}")
    for p in problems:
        print(f"PROBLEM: {p}")
    if not problems:
        print("OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
