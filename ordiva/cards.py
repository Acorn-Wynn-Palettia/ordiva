"""The visible card rows are the program. No eval, names or executable prompts."""

import json
import re
from typing import Any


class Invalid(ValueError):
    """A public error code, translated by the client."""


def check(predicate, code="invalid"):
    if not predicate:
        raise Invalid(code)


def integer(n, lo, hi):
    return type(n) is int and lo <= n <= hi


def label(value, limit=32):
    check(
        isinstance(value, str)
        and 0 < len(value) <= limit
        and value.strip() == value
        and all(c.isprintable() for c in value)
        and not re.search(r"(?i)(sk-|bearer |https?://|api[_ -]?key|gh[pousr]_)", value),
        "badName",
    )
    return value


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        check(key not in obj, "badJson")
        obj[key] = value
    return obj


def parse(raw):
    check(isinstance(raw, str) and len(raw) <= 8192, "badJson")
    raw = raw.strip()
    fence = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", raw, re.DOTALL)
    try:
        return validate(json.loads(fence[1] if fence else raw, object_pairs_hook=_unique))
    except (json.JSONDecodeError, RecursionError) as exc:
        raise Invalid("badJson") from exc


# Queries without numbers always use n=0. Each operation is requested on
# behalf of the original hardware, including when its owner supplies a rule.
QUERIES = {
    "always": 0,
    "cargo": 0,
    "danger": 0,
    "lowHP": 100,
    "lowFunds": 9999,
    "surplus": 9999,
    "lowTimber": 999,
    "lowAlloy": 999,
    "lowCustom": 999,
    "lowGuards": 130,
    "damaged": 0,
}
OPS = {
    "worker": ["mine", "fell", "home"],
    "guard": ["hunt", "defend", "home"],
    "tower": ["fire"],
    "forge": ["smelt", "make"],
    "barracks": ["train"],
    "freighter": ["haul"],
    "core": ["mend"],
}
COMMON = ["wait", "local1", "local2"]
FEE = 2


def _route(plan):
    # World imports the built-in cards. Routes are player-defined, never resolved
    # while the module initializes. Ownership is checked against the running game.
    from .world import HOLD, STORAGE_LIMITS, WEIGHTS

    check(
        type(plan) is dict
        and plan.keys() == {"source", "destination", "resource", "amount", "reserve"},
        "badRoute",
    )
    for key in ("source", "destination"):
        check(
            type(plan[key]) is str and re.fullmatch(r"(?:-1|0|1),(?:-1|0|1)", plan[key]), "badRoute"
        )
    check(plan["source"] != plan["destination"], "badRoute")
    material = plan["resource"]
    check(type(material) is str and material in WEIGHTS, "badRoute")
    check(integer(plan["amount"], 1, HOLD // WEIGHTS[material]), "badRoute")
    check(integer(plan["reserve"], 0, STORAGE_LIMITS[material]), "badRoute")


def validate(card: Any):
    check(type(card) is dict and card.keys() == {"name", "target", "rules"}, "badCard")
    label(card["name"])
    role = card["target"]
    check(type(role) is str and role in OPS, "wrongKind")
    rows = card["rules"]
    check(isinstance(rows, list) and 1 <= len(rows) <= 8, "badCard")
    for i, row in enumerate(rows):
        check(isinstance(row, dict), "badCard")
        uses_recipe = row.get("when") == "lowCustom" or row.get("do") == "make"
        fields = {"when", "n", "do"}
        if uses_recipe:
            fields.add("recipe")
        if row.get("do") == "train":
            fields.add("equip")
        if row.get("do") == "haul":
            fields.add("route")
        check(row.keys() == fields, "badCard")
        if "route" in row:
            check(role == "freighter", "wrongKind")
            _route(row["route"])
        if "equip" in row:
            check(role == "barracks", "wrongKind")
            check(row["equip"] in (None, "patrol", "escort"), "badCard")
        if uses_recipe:
            check(role == "forge", "wrongKind")
            label(row["recipe"], 16)
        when = row["when"]
        check(isinstance(when, str) and when in QUERIES, "badCard")
        hi = QUERIES[when]
        check(integer(row["n"], int(hi > 0), hi), "badCard")
        check(when != "cargo" or role == "worker", "wrongKind")
        check(when != "lowGuards" or role == "barracks", "wrongKind")
        check(when != "always" or i == len(rows) - 1, "unreachable")
        allowed = OPS[role] + COMMON + (["owner"] if role != "core" else [])
        check(row["do"] in allowed, "capability")
    check(rows[-1]["when"] == "always", "fallback")
    return card


def check_recipes(card, blueprints):
    # The library is shared across worlds. A formula must exist in this world
    # before registration or installation, even if the card came from another save.
    check(
        all("recipe" not in row or row["recipe"] in blueprints for row in card["rules"]),
        "missingRecipe",
    )


def _make(target, *rows):
    return {"target": target, "rules": [{"when": when, "n": n, "do": op} for when, n, op in rows]}


# A preset ID is translated when displayed, never executed as a special case.
PRESETS = {
    "miner": _make("worker", ("cargo", 0, "home"), ("always", 0, "mine")),
    "logger": _make("worker", ("cargo", 0, "home"), ("always", 0, "fell")),
    "balance": _make(
        "worker",
        ("cargo", 0, "home"),
        ("lowFunds", 125, "mine"),
        ("lowTimber", 12, "fell"),
        ("always", 0, "mine"),
    ),
    "patrol": _make("guard", ("danger", 0, "hunt"), ("always", 0, "defend")),
    "escort": _make("guard", ("always", 0, "defend")),
    "sentry": _make("tower", ("always", 0, "fire")),
    "foundry": _make(
        "forge", ("lowFunds", 100, "wait"), ("lowAlloy", 5, "smelt"), ("always", 0, "wait")
    ),
    "care": _make("core", ("surplus", 90, "mend"), ("always", 0, "wait")),
    "relay": _make("worker", ("always", 0, "owner")),
    "muster": {
        "target": "barracks",
        "rules": [
            {"when": "lowGuards", "n": 1, "do": "train", "equip": "patrol"},
            {"when": "always", "n": 0, "do": "wait"},
        ],
    },
}
PRESETS = {key: validate({"name": key, **card}) for key, card in PRESETS.items()}
DEFAULT_CARD = {
    "worker": "miner",
    "guard": "patrol",
    "tower": "sentry",
    "forge": "foundry",
    "barracks": "muster",
    "core": "care",
}


def decide(actor, owner, library, query, provider=None, port=0, trace=()):
    """Resolve a synchronous call. Dispatch produces at most one T4 request."""
    provider = actor if provider is None else provider
    frame = (provider["id"], port)
    check(frame not in trace and len(trace) < 6, "cycle")
    check(actor["side"] == provider["side"] == owner["side"], "denied")
    key = provider["cards"][port]
    check(key and key in library, "emptyPort")
    card = library[key]
    check(card["target"] == actor["kind"], "wrongKind")
    for rule in card["rules"]:
        if query(rule["when"], rule["n"], rule.get("recipe")):
            op = rule["do"]
            if op.startswith("local") or op == "owner":
                target = owner if op == "owner" else provider
                index = 1 if op == "owner" else int(op[-1])
                return decide(actor, owner, library, query, target, index, (*trace, frame))
            check(op == "wait" or op in OPS[actor["kind"]], "capability")
            return rule, [*trace, frame]
    raise Invalid("fallback")
