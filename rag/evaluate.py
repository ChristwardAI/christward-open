"""Measures how often search finds the right passages.

uv run --group rag python rag/evaluate.py [--index FILE] [--held-out] [--misses]
"""

import argparse
import time
import tomllib
from pathlib import Path

from search import INDEX, MODES, ROOT, Library

QUESTIONS = ROOT / "rag" / "questions.toml"


def first_hit(results: list[dict], wanted: set[str]) -> int | None:
    """The place of the first result that holds a wanted passage, itself or beside it."""
    for place, result in enumerate(results, 1):
        if wanted & {p["id"] for p in [result["passage"], *result["related"]]}:
            return place
    return None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, default=INDEX)
    parser.add_argument("--held-out", action="store_true")
    parser.add_argument("--misses", action="store_true")
    args = parser.parse_args()

    library = Library(args.index)
    questions = tomllib.loads(QUESTIONS.read_text("utf-8"))["question"]
    questions = [q for q in questions if q["held_out"] == args.held_out]
    answerable = [q for q in questions if q["find"]]
    modes = MODES if library.vectors is not None else MODES[:1]
    if len(modes) > 1:
        library.search("warm up", mode="judged")  # Loading the models should not count as search time.
    print(f"{len(answerable)} questions with an answer in the library")
    for mode in modes:
        places, seconds = [], []
        for question in answerable:
            start = time.perf_counter()
            results = library.search(question["text"], mode=mode)
            seconds.append(time.perf_counter() - start)
            places.append(first_hit(results, set(question["find"])))
        top = {n: sum(p is not None and p <= n for p in places) for n in (1, 3, 10)}
        middle = sorted(seconds)[len(seconds) // 2] * 1000
        print(f"{mode:8} first {top[1]}, top 3 {top[3]}, top 10 {top[10]}, {middle:.0f} ms")
        if args.misses:
            for question, place in zip(answerable, places, strict=True):
                if place is None:
                    print(f"    missed: {question['text']}")
    if len(modes) > 1:
        print("Fit of the best result, for questions with and without an answer")
        for question in sorted(questions, key=lambda q: not q["find"]):
            best = library.search(question["text"], 1, "judged")[0]
            verdict = "likely" if best["likely"] else "unlikely"
            answer = "yes" if question["find"] else "NO "
            print(f"    {best['fit']:6.2f} {verdict:8} {answer} {question['text']}")
