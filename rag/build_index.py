"""Builds the search file from the library's passages.

uv run --group rag python rag/build_index.py [--model NAME] [--out FILE]
Without --model it holds keywords only, which takes seconds and needs no download.
"""

import argparse
import json
import re
import sqlite3
from collections import defaultdict
from pathlib import Path

import numpy as np

from embed import MODELS, Model
from search import INDEX, ROOT

LIBRARY = ROOT / "library"
# A long answer covers several points, so it is compared piece by piece.
PIECE_WORDS = 250
# A verse is often too short to understand alone, so groups of verses are compared too.
# Each group is this many verses either side of every third verse, so that groups overlap.
GROUP_SIDE = 2
GROUP_STEP = 3


def title_of(passage: dict) -> str:
    section = passage["section"]
    if "book" in section:
        names = dict.fromkeys([section["modern_book"], section["book"]])
        title = " / ".join(names) + (f" {section['chapter']}" if section["chapter"] else "")
        return f"{title}: {passage['heading']}" if passage.get("heading") else title
    keys = ("decree", "title", "question_title", "article_title")
    parts = [section.get(key) for key in keys]
    if passage["id"].startswith("trent/"):  # People name the council, but its texts don't.
        parts.insert(0, "Council of Trent")
    if "headings" in section:
        # Its other name, because "Council of Trent" would push the council's own words down.
        parts = ["Roman Catechism", section["chapter"], *section["headings"]]
    return ". ".join(part for part in parts if part)


def text_of(passage: dict) -> str:
    return passage.get("text") or f"{passage['question']}\n{passage['answer']}"


def pieces(text: str) -> list[str]:
    """Splits a long text between paragraphs, or between sentences if one is long."""
    if len(text.split()) <= PIECE_WORDS:
        return [text]
    parts, current, size = [], "", 0
    for unit in re.split(r"(?<=[.;:?!])\s+|\n", text):
        length = len(unit.split())
        if current and size + length > PIECE_WORDS:
            parts.append(current)
            current, size = "", 0
        current, size = f"{current} {unit}".strip(), size + length
    return [*parts, current]


def verse_groups(passages: list[dict]) -> list[tuple[int, str]]:
    """The groups of verses, each with the number of the passage in its middle."""
    chapters = defaultdict(list)
    for number, passage in enumerate(passages):
        if passage.get("kind") == "verse":
            chapters[passage["id"].rsplit("/", 1)[0]].append(number)
    groups = []
    for numbers in chapters.values():
        for middle in range(min(1, len(numbers) - 1), len(numbers) + 1, GROUP_STEP):
            middle = min(middle, len(numbers) - 1)
            around = numbers[max(0, middle - GROUP_SIDE) : middle + GROUP_SIDE + 1]
            groups.append((numbers[middle], " ".join(passages[n]["text"] for n in around)))
    return groups


def load_passages(library: Path = LIBRARY) -> list[dict]:
    files = sorted(library.glob("*/passages/*.jsonl"))
    lines = [line for file in files for line in file.read_text("utf-8").splitlines()]
    return [json.loads(line) for line in lines]


def build(passages: list[dict], out: Path, model_name: str = "", embed=None) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    draft = out.with_suffix(".partial")
    draft.unlink(missing_ok=True)
    db = sqlite3.connect(draft)
    db.executescript(
        """
        CREATE TABLE about (key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE passages (number INTEGER PRIMARY KEY, id TEXT UNIQUE, kind TEXT,
            book TEXT, modern_book TEXT, chapter TEXT, modern_psalm TEXT, data TEXT);
        CREATE VIRTUAL TABLE words USING fts5(title, text, tokenize='porter unicode61');
        CREATE TABLE vectors (passage INTEGER, vector BLOB);
        """
    )
    for number, passage in enumerate(passages):
        section = passage["section"]
        db.execute(
            "INSERT INTO passages VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                number,
                passage["id"],
                passage.get("kind"),
                section.get("book"),
                section.get("modern_book"),
                section.get("chapter"),
                section.get("modern_psalm"),
                json.dumps(passage, ensure_ascii=False),
            ),
        )
        db.execute(
            "INSERT INTO words (rowid, title, text) VALUES (?, ?, ?)",
            (number, title_of(passage), text_of(passage)),
        )
    if model_name:
        embed = embed or Model(MODELS[model_name]).passages
        owners, texts = [], []
        for number, passage in enumerate(passages):
            for piece in pieces(text_of(passage)):
                owners.append(number)
                texts.append((title_of(passage), piece))
        for number, text in verse_groups(passages):
            owners.append(number)
            texts.append((title_of(passages[number]), text))
        vectors = np.asarray(embed(texts), dtype="<f4")
        db.executemany(
            "INSERT INTO vectors VALUES (?, ?)",
            zip(owners, (vector.tobytes() for vector in vectors), strict=True),
        )
    db.execute("INSERT INTO about VALUES ('model', ?)", (model_name,))
    db.commit()
    db.close()
    draft.replace(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=MODELS, default="")
    parser.add_argument("--out", type=Path, default=INDEX)
    args = parser.parse_args()
    build(load_passages(), args.out, args.model)
    print(f"Wrote {args.out} ({args.out.stat().st_size / 1e6:.0f} MB)")
