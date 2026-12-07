"""CLINC150 (Larson et al., EMNLP 2019, CC BY 3.0) as a side check of the Room Benchmark: which AI member?

The dataset (github.com/clinc/oos-eval, data/data_full.json and data/domains.json) holds single requests a
person typed to an assistant, each labelled by crowd workers with one of 150 intents in 10 domains, plus
out-of-scope requests that fit no intent. Test split: 30 requests per intent (4,500) and 1,000 out of scope.

Mapping into our replay format (one chat per request):
  room      one person, "User"; nine AI members. Eight specialists, one per task domain, each described in
            one line written by us from the domain's intent names (never from test requests). The ninth,
            "Assistant", is the default general assistant: it takes the two domains that are about the
            assistant itself (small_talk, meta) and everything out of scope.
  messages  the request, as the room's only message
  labels    one_of [the domain's member]; out of scope, small_talk and meta -> one_of [Assistant].
            situation = the domain, or "oos"

This asks only "which member". There is no history, no @-mention and no second person, so no rule settles
a request: every one goes to the judge. The gold member is arguable for part of the sample: some intents sit
between two members (a travel notice to the bank, a time zone, an exchange rate), "out of scope" means
outside the 150 intents rather than outside the eight topics, and some small_talk and meta requests ("later",
"stop", "that's right") answer an assistant turn that is not in the chat. Report the eight task domains,
small_talk + meta, and out of scope separately.
Published CLINC150 scores are 150-way intent accuracy and are not comparable with this 9-way task.

Sample: within each domain, requests sorted by (intent, position in the file) and the ones at positions
floor(i * total / n) kept, so every intent is represented; the same for out of scope.

    python -m participation_router.external.clinc150 convert <data_full.json> <domains.json> <out_dir> \\
        [--per-domain 40] [--oos 100]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

GENERAL = "Assistant"
#: domain -> (member name, handle, one-line description). Written from the intent names in domains.json.
MEMBERS = {
    "banking": ("Banker", "banker",
        "bank accounts: balances, transfers, bills and minimum payments, transactions, interest "
        "rates, PINs, routing numbers, checks, fraud, frozen or blocked accounts"),
    "credit_cards": ("Cards", "cards",
        "credit cards: limits, APR, rewards, lost, damaged or declined cards, replacements and "
        "expiry, applications, credit score, international fees"),
    "kitchen_and_dining": ("Chef", "chef",
        "food and eating out: recipes, ingredients and substitutes, nutrition, cooking times, how "
        "long food keeps, meal ideas, restaurant suggestions, reviews, wait times and reservations"),
    "home": ("Home", "home",
        "running the household: shopping and to-do lists, reminders, calendar, smart-home devices, "
        "music and playlists, placing and tracking orders"),
    "auto_and_commute": ("Driver", "driver",
        "car and getting around: fuel, tires, oil changes, maintenance, jump starts, mileage, "
        "traffic, directions and distances, current location, ride hailing"),
    "travel": ("Travel", "travel",
        "trips abroad: flights, hotels, car rental, visas, vaccines, luggage, plug types, time zones, "
        "travel alerts and notices, places to visit, exchange rates, translation"),
    "utility": ("Tools", "tools",
        "quick tools: time, date, weather, timers, alarms, calculator, unit conversion, definitions, "
        "spelling, coin flips and dice, calls and texts, finding the phone, sharing location"),
    "work": ("HR", "hr",
        "work and pay: paid time off, holidays, meetings, payday, direct deposit, taxes and tax "
        "forms, income, insurance, retirement accounts"),
}
GENERAL_DESCRIPTION = ("the general assistant: small talk, questions about itself, its own settings, "
                       "and anything no other member covers")
GENERAL_DOMAINS = ("small_talk", "meta")
TS = "2026-06-10T12:00:00"


def room() -> dict:
    members = [{"name": GENERAL, "handle": "assistant", "description": GENERAL_DESCRIPTION, "default": True}]
    members += [{"name": n, "handle": h, "description": d} for n, h, d in MEMBERS.values()]
    return {"people": ["User"], "ai_members": members}


def _spread(items: list, n: int) -> list:
    return items if n >= len(items) else [items[i * len(items) // n] for i in range(n)]


def sample(data: dict, domains: dict, per_domain: int = 40, oos: int = 100) -> list[tuple[str, str, str]]:
    """-> [(domain or "oos", intent, request)], domains in domains.json order, then out of scope."""
    intent_domain = {i: d for d, intents in domains.items() for i in intents}
    by_domain: dict[str, list] = {d: [] for d in domains}
    for pos, (text, intent) in enumerate(data["test"]):
        by_domain[intent_domain[intent]].append((intent, pos, text))
    picked = []
    for d, rows in by_domain.items():
        picked += [(d, intent, text) for intent, _, text in _spread(sorted(rows), per_domain)]
    picked += [("oos", "oos", text) for text, _ in _spread(list(data["oos_test"]), oos)]
    return picked


def write_converted(data_path: Path, domains_path: Path, out: Path, per_domain: int = 40, oos: int = 100) -> dict:
    data = json.loads(data_path.read_text(encoding="utf-8"))
    domains = json.loads(domains_path.read_text(encoding="utf-8"))
    unknown = set(domains) - set(MEMBERS) - set(GENERAL_DOMAINS)
    if unknown:
        raise ValueError(f"domains without a member: {sorted(unknown)}")
    picked = sample(data, domains, per_domain, oos)
    chats = out / "chats"
    chats.mkdir(parents=True, exist_ok=True)
    the_room = json.dumps(room(), ensure_ascii=False, indent=1)
    labels = []
    for k, (domain, intent, text) in enumerate(picked):
        chat = f"clinc_{k:04d}"
        member = MEMBERS[domain][0] if domain in MEMBERS else GENERAL
        (chats / f"{chat}.room.json").write_text(the_room, encoding="utf-8")
        (chats / f"{chat}.jsonl").write_text(
            json.dumps({"id": "m1", "ts": TS, "sender": "User", "text": text}, ensure_ascii=False) + "\n",
            encoding="utf-8")
        labels.append({"chat": chat, "id": "m1", "situation": domain,
                       "answer": {"kind": "one_of", "members": [member]}, "note": f"CLINC150 test, intent {intent}"})
    (out / "labels.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in labels),
                                      encoding="utf-8")
    return {"sampled": len(picked), "to_general": sum(x["answer"]["members"] == [GENERAL] for x in labels)}


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="participation_router.external.clinc150")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("convert")
    c.add_argument("data", type=Path)
    c.add_argument("domains", type=Path)
    c.add_argument("out", type=Path)
    c.add_argument("--per-domain", type=int, default=40)
    c.add_argument("--oos", type=int, default=100)
    a = p.parse_args(argv)
    print(json.dumps(write_converted(a.data, a.domains, a.out, a.per_domain, a.oos)))


if __name__ == "__main__":
    main()
