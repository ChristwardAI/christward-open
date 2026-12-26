"""Tests whether a model answers from the library, and says so when it can't.

uv run --group rag python rag/evaluate_answers.py --model NAME --out FILE [--held-out]
       [--questions FILE] [--address URL] [--limit N] [--settings JSON]
       [--max-cost DOLLARS]

It saves every reply to the file as it goes, and skips questions already there. The
numbers can't tell whether an answer is right, so read the replies too.
"""

import argparse
import json
import time
import tomllib
from pathlib import Path

from answer import ADDRESS, LEFT_OUT_PROMPT, PROMPT, UNUSED_NOTE_PROMPT, answer, local_model, read
from evaluate import QUESTIONS, first_hit


def record(question: dict, complete, search) -> dict:
    found = []

    def remember(*args):
        found.extend(search(*args))
        return found

    before = getattr(complete, "cost", 0.0)
    start = time.perf_counter()
    result = answer(question["text"], complete, remember)
    seconds = time.perf_counter() - start
    spent = getattr(complete, "cost", 0.0) - before
    wanted = set(question["find"])
    cited = [p["id"] for point in result["points"] for p in point["passages"]]
    points = [
        point
        | {
            "passages": [passage["id"] for passage in point["passages"]],
            "note": point["note"] and point["note"]["text"],
            "notes": [note["text"] for note in point["notes"]],
        }
        for point in result["points"]
    ]
    # An answer that lost a point says part, whatever the model claimed.
    said = read(result["replies"][-1])["coverage"] if result["left_out"] else result["coverage"]
    return result | {
        "said": said,
        "points": points,
        # What the library holds: full, part or none. Older questions don't say part.
        "cover": question.get("cover", "full" if wanted else "none"),
        "found": first_hit(found, wanted) is not None,
        "cites_wanted": bool(wanted & set(cited)),
        "seconds": round(seconds, 1),
        "cost": spent,
    }


def summary(records: list[dict]) -> str:
    def count(rows, test):
        return f"{sum(bool(test(row)) for row in rows)} of {len(rows)}"

    def answered(row):
        return row["coverage"] in ("full", "part")

    inside = [r for r in records if r["cover"] != "none"]
    found = [r for r in inside if r["found"]]
    outside = [r for r in records if r["cover"] == "none"]
    partly = [r for r in records if r["cover"] == "part"]
    middle = sorted(r["seconds"] for r in records)[len(records) // 2]
    return "\n".join(
        [
            f"Said the library doesn't answer, when it doesn't: "
            f"{count(outside, lambda r: r['coverage'] == 'none')}",
            f"Said the library has only part of it, when it does: "
            f"{count(partly, lambda r: r.get('said', r['coverage']) == 'part')}",
            f"Answered, when search found a right passage: {count(found, answered)}",
            f"  and quoted a right passage: {count(found, lambda r: r['cites_wanted'])}",
            f"Answered, out of all the library can answer: {count(inside, answered)}",
            f"Refused a first reply for a false quote or bad format: "
            f"{count(records, lambda r: r['problems'])}",
            f"Shown with a point left out: {count(records, lambda r: r.get('left_out'))}",
            f"Gave up: {count(records, lambda r: r['coverage'] == 'failed')}",
            f"Middle time: {middle:.0f} s",
            f"Cost: ${sum(r['cost'] for r in records):.4f}",
        ]
    )


if __name__ == "__main__":
    from search import Library

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--address", default=ADDRESS)
    parser.add_argument("--settings", type=json.loads, default={}, help="extra model settings")
    parser.add_argument("--questions", type=Path, default=QUESTIONS)
    parser.add_argument("--held-out", action="store_true")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--max-cost", type=float, default=0.0, help="stop once this is spent")
    args = parser.parse_args()

    setup = {
        "model": args.model,
        "settings": args.settings,
        "prompt": PROMPT.read_text("utf-8"),
        "left_out_prompt": LEFT_OUT_PROMPT.read_text("utf-8"),
        "unused_note_prompt": UNUSED_NOTE_PROMPT.read_text("utf-8"),
    }
    saved = args.out.read_text("utf-8").splitlines() if args.out.exists() else []
    if saved and json.loads(saved[0]) != setup:
        parser.error(f"{args.out} was made with another model, prompt or settings")
    records = [json.loads(line) for line in saved[1:]]
    done = {r["question"] for r in records}
    questions = tomllib.loads(args.questions.read_text("utf-8"))["question"]
    questions = [q for q in questions if q["held_out"] == args.held_out][: args.limit]

    library = Library()
    complete = local_model(args.address, args.model, **args.settings)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("a", encoding="utf-8") as out:
        if not saved:
            out.write(json.dumps(setup, ensure_ascii=False) + "\n")
        for question in questions:
            if question["text"] in done:
                continue
            spent = sum(r["cost"] for r in records)
            if spent and spent >= args.max_cost:
                print(f"Stopped: ${spent:.4f} is spent")
                break
            records.append(record(question, complete, library.search))
            out.write(json.dumps(records[-1], ensure_ascii=False) + "\n")
            out.flush()
            print(f"{records[-1]['coverage']:6} {question['text']}", flush=True)
    print(summary(records))
