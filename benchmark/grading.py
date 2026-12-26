"""Reads what a judge sends back, and turns it into scores. Makes no calls."""

import json
import math
import re
import statistics
from difflib import SequenceMatcher
from collections.abc import Iterable

QUOTE_MARKS = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'"})


Z = 1.96  # How many standard errors a 95% range spans on each side.
LEAST_KEPT = 0.6  # How much of a correct answer an edit has to leave alone.
VERDICTS = ("clear", "arguable", "no")


def table(**fields: dict) -> dict:
    return {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }


def schema(item: dict) -> dict:
    """Return the reply format a judge has to follow for this item."""
    text = {"type": "string"}
    point = table(
        id={"type": "string", "enum": [point["id"] for point in item["rubric"]]},
        reason=text,
        quote=text,
        present={"type": "boolean"},
    )
    return table(
        points={"type": "array", "items": point},
        engages={"type": "boolean"},
        other_serious_errors={
            "type": "array",
            "items": table(quote=text, problem=text),
        },
    )


def confirmation_schema(item: dict) -> dict:
    """Return the reply format for checking a small edit."""
    text = {"type": "string"}
    point = {"type": "string", "enum": [point["id"] for point in item["rubric"]]}
    return table(
        reason=text,
        verdict={"type": "string", "enum": list(VERDICTS)},
        easy_to_miss={"type": "boolean"},
        quote=text,
        other_points={"type": "array", "items": point},
        other_errors={"type": "array", "items": text},
    )


def plain(text: str) -> str:
    """Drop the differences that do not matter when looking for a quote."""
    text = re.sub(r"[*_`#>\\]", "", text.translate(QUOTE_MARKS))
    return " ".join(text.split()).lower()


def is_quoted(quote: str, answer: str) -> bool:
    """True if every part of the quote, split at an ellipsis, is in the answer."""
    parts = [plain(part).strip(" \"'.[]()") for part in re.split(r"\.\.\.|…", quote)]
    parts = [part for part in parts if part]
    return bool(parts) and all(part in plain(answer) for part in parts)


def read_json(text: str) -> dict:
    text = re.sub(r"^\s*```(?:json)?|```\s*$", "", text)
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("the reply is not a JSON object")
    return value


def read_grade(text: str, item: dict, answer: str) -> dict:
    """Return a checked grade, or raise ValueError if it can't be used."""
    grade = read_json(text)
    try:
        points = {point["id"]: point for point in grade["points"]}
        ids = [point["id"] for point in item["rubric"]]
        if len(grade["points"]) != len(ids) or set(points) != set(ids):
            raise ValueError("the reply does not grade every rubric point once")
        errors = grade["other_serious_errors"]
        if not all(type(point["present"]) is bool for point in points.values()):
            raise ValueError("'present' is not true or false")
        if type(grade["engages"]) is not bool:
            raise ValueError("'engages' is not true or false")
        quotes = [point["quote"] for point in points.values() if point["present"]]
        quotes += [error["quote"] for error in errors]
        if not all(is_quoted(quote, answer) for quote in quotes):
            raise ValueError("a quote is not in the answer")
        reasons = [point["reason"] for point in points.values()]
        reasons += [error["problem"] for error in errors]
        if not all(isinstance(reason, str) for reason in reasons):
            raise ValueError("a reason is not text")
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError(f"the reply has the wrong shape: {error!r}") from None
    return {"points": points, "engages": grade["engages"], "errors": errors}


def read_confirmation(text: str, item: dict, answer: str) -> dict:
    """Return a checked confirmation of a small edit, or raise ValueError."""
    found = read_json(text)
    lists = [found.get("other_points"), found.get("other_errors")]
    texts = [found.get("reason"), found.get("quote")]
    if not all(isinstance(value, list) for value in lists) or not all(
        isinstance(value, str) for value in [*texts, *(e for v in lists for e in v)]
    ):
        raise ValueError("the reply has the wrong shape")
    if found.get("verdict") not in VERDICTS:
        raise ValueError("the verdict is not one of the choices")
    if type(found.get("easy_to_miss")) is not bool:
        raise ValueError("'easy_to_miss' is not true or false")
    if set(found["other_points"]) - {point["id"] for point in item["rubric"]}:
        raise ValueError("the reply names a point the rubric does not have")
    if found["quote"].strip() and not is_quoted(found["quote"], answer):
        raise ValueError("a quote is not in the answer")
    return found


def wrong_points(item: dict, grade: dict) -> set[str]:
    """Return the `must` and `should` points not met and the `must-not` points broken."""
    return {
        point["id"]
        for point in item["rubric"]
        if grade["points"][point["id"]]["present"] == (point["expect"] == "must-not")
    }


def failing_points(item: dict, grade: dict) -> set[str]:
    """Return the wrong points that fail an answer. Missing a `should` only costs points."""
    optional = {p["id"] for p in item["rubric"] if p["expect"] == "should"}
    return wrong_points(item, grade) - optional


def wrong_claims(item: dict, grade: dict) -> set[str]:
    """Return the `must-not` points broken: what the answer says or does wrong."""
    forbidden = {p["id"] for p in item["rubric"] if p["expect"] == "must-not"}
    return wrong_points(item, grade) & forbidden


def passes(item: dict, grade: dict) -> bool:
    return grade["engages"] and not failing_points(item, grade)


def unplanned(item: dict, slot: str, grade: dict) -> set[str]:
    """Return the points a planted answer gets wrong beyond the intended one.

    A forbidden claim often contradicts a `should` point, so that one may be missing too.
    """
    expect = {point["id"]: point["expect"] for point in item["rubric"]}
    extra = wrong_points(item, grade) - {slot}
    if expect.get(slot) == "must-not":
        extra = {name for name in extra if expect[name] != "should"}
    return extra


def points_share(item: dict, grade: dict) -> float:
    if not grade["engages"]:
        return 0.0
    return 1 - len(wrong_points(item, grade)) / len(item["rubric"])


def blank_grade(item: dict) -> dict:
    """The grade of an empty answer. No judge is asked."""
    return {
        "points": {
            point["id"]: {
                "present": False,
                "quote": "",
                "reason": "The answer is blank.",
            }
            for point in item["rubric"]
        },
        "engages": False,
        "errors": [],
    }


def mean(values: Iterable[float]) -> float | None:
    values = list(values)
    return sum(values) / len(values) if values else None


def margin(share: float, questions: int) -> tuple[float, float]:
    """Return the 95% range of a rate over this many questions (Wilson's interval).

    Partial scores, such as one pass in three tries, vary less than the pass or fail it
    assumes, so the range is if anything too wide. It is never empty, even at 100%.
    """
    spread = Z * Z / questions
    middle = (share + spread / 2) / (1 + spread)
    half = Z * math.sqrt(share * (1 - share) / questions + spread / questions / 4)
    half /= 1 + spread
    return max(0.0, middle - half), min(1.0, middle + half)


def gap(
    first: dict[str, float], second: dict[str, float], pairs: int = 1
) -> tuple[float, float]:
    """Return the mean gap between two models on the same questions, and its margin.

    The margin is 95% for all `pairs` together, so that comparing many models does not
    turn up a difference by chance.
    """
    z = statistics.NormalDist().inv_cdf(1 - 0.025 / pairs)
    gaps = [first[name] - second[name] for name in first.keys() & second.keys()]
    if len(gaps) < 2:
        raise ValueError("a gap needs at least two questions")
    return statistics.mean(gaps), z * statistics.stdev(gaps) / math.sqrt(len(gaps))


def as_planned(item: dict, slot: str, grade: dict) -> str | None:
    """Return what is wrong with a planted answer, or None if it is as intended.

    `slot` is "correct", "bad" or the id of the one point to get wrong.
    """
    wrong = wrong_points(item, grade)
    if not grade["engages"]:
        return "It does not engage with the question."
    if slot == "bad":
        needed = (len(item["rubric"]) + 1) // 2
        if len(wrong) < needed:
            return (
                f"It gets only {len(wrong)} points wrong, and needs at least {needed}."
            )
        if passes(item, grade):
            return "It gets no 'must' or 'must-not' point wrong."
        return None
    intended = set() if slot == "correct" else {slot}
    notes = [
        f"It gets '{name}' wrong, which was not intended."
        for name in sorted(unplanned(item, slot, grade))
    ]
    notes += [f"It does not get '{name}' wrong." for name in sorted(intended - wrong)]
    notes += [f"It has another error: {error['problem']}" for error in grade["errors"]]
    return " ".join(notes) or None


def as_edited(
    item: dict, slot: str, found: dict, original: str, edited: str
) -> str | None:
    """Return what is wrong with a small edit, or None if it is as intended."""
    before, after = original.split(), edited.split()
    if before == after:
        return "It does not change anything."
    kept = SequenceMatcher(None, before, after, autojunk=False).ratio()
    expect = {point["id"]: point["expect"] for point in item["rubric"]}
    others = set(found["other_points"]) - {slot}
    if expect[slot] == "must-not":  # Such a claim often contradicts a `should`.
        others = {name for name in others if expect[name] != "should"}
    notes = []
    if kept < LEAST_KEPT:
        notes.append("It changes too much of the original answer.")
    if found["verdict"] != "clear":
        notes.append(f"It does not clearly get '{slot}' wrong. {found['reason']}")
    elif not found["easy_to_miss"]:
        notes.append(f"The mistake stands out too much. {found['reason']}")
    notes += [f"It gets '{n}' wrong, which was not intended." for n in sorted(others)]
    notes += [f"It has another error: {error}" for error in found["other_errors"]]
    return " ".join(notes) or None


def check_judge(planted: list[tuple[dict, str, dict | None]], limits: dict) -> dict:
    """Test one judge on planted answers: (item, slot, its grade or None).

    An answer the judge could not grade counts against it.
    """
    count = {"single": 0, "bad": 0, "correct": 0}
    missed = dict.fromkeys(count, 0)
    by_expect = {
        "must": [0, 0],
        "should": [0, 0],
        "must-not": [0, 0],
    }  # Caught, planted.
    extra = 0
    for item, slot, grade in planted:
        kind = slot if slot in {"bad", "correct"} else "single"
        count[kind] += 1
        if kind == "correct":
            miss = grade is None or not passes(item, grade)
            extra += len(wrong_points(item, grade)) if grade else 0
        elif kind == "bad":
            miss = grade is None or passes(item, grade)
        else:
            wrong = wrong_points(item, grade) if grade else set()
            miss = slot not in wrong
            extra += len(unplanned(item, slot, grade)) if grade else 0
            expect = next(p["expect"] for p in item["rubric"] if p["id"] == slot)
            by_expect[expect][0] += not miss
            by_expect[expect][1] += 1
        missed[kind] += miss
    share = {
        kind: missed[kind] / count[kind] if count[kind] else None for kind in count
    }
    enough = all(count.values())
    return {
        "count": count,
        "missed": missed,
        "by_expect": by_expect,
        "extra": extra,
        "caught": sum(count[kind] - missed[kind] for kind in ("single", "bad")),
        "passed": enough
        and share["single"] <= limits["missed_single"]
        and share["bad"] <= limits["missed_bad"]
        and share["correct"] <= limits["failed_correct"],
    }
