"""Builds a work's passages from its source text, corrections and notes.

Run from the repository root: uv run python library/build.py [--check]
With --check it writes nothing and fails if a passages file is out of date.
"""

import json
import re
import sys
import tomllib
from datetime import date
from pathlib import Path

from bible import parse_bible
from roman_catechism import parse_roman_catechism
from summa import PARTS, parse_summa
from trent import parse_trent

LIBRARY = Path(__file__).resolve().parent
KINDS = {"scripture", "catechism", "theologian", "council", "papal-document"}
AUTHORITY_LEVELS = {
    "defined-dogma",
    "definitive-teaching",
    "ordinary-teaching",
    "discipline",
    "theological-opinion",
    "open-question",
}
# Only the founder sets founder-reviewed, and nothing here enforces that yet.
NOTE_STATUSES = {"draft", "source-checked"}
WORK_FIELDS = {
    "id", "title", "short_title", "author", "translator", "language", "kind",
    "coverage", "caution", "edition", "digital_copy", "rights",
}  # fmt: skip
EDITION_FIELDS = {"publisher", "date", "date_note", "scan_url"}
COPY_FIELDS = {
    "provider", "url", "downloaded_on", "sha256", "transcriber", "changes",
}  # fmt: skip
RIGHTS_FIELDS = {"status", "country", "reason"}
CORRECTION_FIELDS = {"passage", "field", "old", "new", "page"}
NOTE_FIELDS = {
    "passages", "text", "source", "authority", "status", "checked_by", "checked_on",
}  # fmt: skip
SOURCE_FIELDS = {"title", "author", "date", "locator"}
TEXT_FIELDS = {"question", "answer", "text", "after"}

# No. 2 writes "1. Q." and No. 3 writes "Q. 130. {1}", where the number in
# braces is the same question in No. 2. No. 3 also has prayers before its lessons,
# under a heading of their own that ends in a full stop.
LESSON = re.compile(r"LESSON [A-Z-]+\.?\n(.+?)\.?")
PRAYER = re.compile(r"([A-Z][A-Z' ,-]+)\.")
QUESTION = re.compile(
    r"(?:(\d+)\. Q\.|Q\. (\d+)\.(?: \{(\d+)\})?) (.+?)\nA\. (.+)", re.DOTALL
)
BLOCK_START = re.compile(
    r"\n+(?=LESSON |\d+\. Q\. |Q\. \d+\. )|\n{2,}(?=[A-Z][A-Z' ,-]+\.\n)"
)


class LibraryError(ValueError):
    """A work's files are incomplete or disagree with each other."""


def require(condition: object, message: str) -> None:
    if not condition:
        raise LibraryError(message)


def check_fields(table: dict, fields: set[str], where: str) -> None:
    require(
        table.keys() == fields,
        f"{where}: missing or unknown fields {sorted(table.keys() ^ fields)}",
    )
    for name, value in table.items():
        require(value not in ("", []), f"{where}: {name} is empty")


def load_work(folder: Path) -> dict:
    work = tomllib.loads((folder / "work.toml").read_text(encoding="utf-8"))
    check_fields(work, WORK_FIELDS, "work.toml")
    check_fields(work["edition"], EDITION_FIELDS, "work.toml edition")
    check_fields(work["digital_copy"], COPY_FIELDS, "work.toml digital_copy")
    check_fields(work["rights"], RIGHTS_FIELDS, "work.toml rights")
    require(work["id"] == folder.name, "work.toml: id differs from the folder name")
    require(work["kind"] in KINDS, f"work.toml: unknown kind {work['kind']}")
    require(
        work["rights"]["status"] == "public-domain",
        "work.toml: only public-domain texts can be added",
    )
    return work


def join_lines(text: str) -> str:
    """Undo line wrapping, but keep numbered points on their own lines."""
    text = re.sub(r"\n+(?= *\d+\. )", "\0", text.strip())
    # Points written "(1)" are a list only when they start a paragraph.
    paragraphs = re.split(r"\n{2,}", text)
    text = "\0".join(
        re.sub(r"\n(?=\(\d+\) )", "\0", p) if p.startswith("(1) ") else p
        for p in paragraphs
    )
    text = re.sub(r"\s+", " ", text.replace("\0", " \0"))
    return re.sub(r" ?\0 ?", "\n", text)


def parse_catechism(text: str) -> list[dict]:
    passages = []
    section = None
    lessons = 0
    for block in BLOCK_START.split(text.strip()):
        block = block.strip()
        if heading := LESSON.fullmatch(block):
            lessons += 1
            section = {"number": lessons, "title": heading[1]}
        elif heading := PRAYER.fullmatch(block):
            section = {"number": None, "title": heading[1]}
        elif question := QUESTION.fullmatch(block):
            require(section, f"unrecognized text: {block[:60]!r}")
            passage = {
                "locator": question[1] or question[2],
                "section": section,
                "question": join_lines(question[4]),
                "answer": join_lines(question[5]),
            }
            if question[3]:
                passage["also_in"] = f"baltimore-2/{question[3]}"
            passages.append(passage)
        else:
            raise LibraryError(f"unrecognized text: {block[:60]!r}")
    return passages


def apply_corrections(passages: dict[str, dict], corrections: list[dict]) -> None:
    for fix in corrections:
        where = f"corrections.toml, passage {fix.get('passage')}"
        check_fields(fix, CORRECTION_FIELDS, where)
        require(type(fix["page"]) is int, f"{where}: page is not a whole number")
        passage = passages.get(fix["passage"])
        require(passage, f"{where}: no such passage")
        require(fix["field"] in TEXT_FIELDS & passage.keys(), f"{where}: unknown field")
        text = passage[fix["field"]]
        require(text.count(fix["old"]) == 1, f"{where}: old words not found once")
        passage[fix["field"]] = text.replace(fix["old"], fix["new"])
        passage["corrected"] = True


def attach_notes(passages: dict[str, dict], notes: list[dict]) -> None:
    for note in notes:
        where = f"notes.toml, passages {note.get('passages')}"
        check_fields(note, NOTE_FIELDS, where)
        check_fields(note["source"], SOURCE_FIELDS, f"{where} source")
        require(note["authority"] in AUTHORITY_LEVELS, f"{where}: unknown authority")
        require(note["status"] in NOTE_STATUSES, f"{where}: unknown status")
        require(type(note["checked_on"]) is date, f"{where}: checked_on is not a date")
        locators = note["passages"]
        require(
            isinstance(locators, list) and len(locators) == len(set(locators)),
            f"{where}: passages must be a list without repeats",
        )
        attached = {k: v for k, v in note.items() if k != "passages"}
        attached["checked_on"] = note["checked_on"].isoformat()
        for locator in locators:
            require(locator in passages, f"{where}: no passage {locator}")
            passages[locator]["notes"].append(attached)


def load_repairs(folder: Path) -> list[dict]:
    repairs = tomllib.loads((folder / "repairs.toml").read_text(encoding="utf-8"))
    require(repairs.keys() == {"repairs"}, "repairs.toml: expected only repairs")
    return repairs["repairs"]


def catechism_passages(folder: Path, work: dict) -> list[dict]:
    if (folder / "source/catechism.md").exists():  # In chapters, not questions.
        source = (folder / "source/catechism.md").read_text(encoding="utf-8")
        return parse_roman_catechism(source)
    source = (folder / "source/questions.txt").read_text(encoding="utf-8")
    if (folder / "repairs.toml").exists():
        for repair in load_repairs(folder):
            found = source.count(repair["old"])
            require(found == 1, f"repairs.toml: not found once: {repair['old']!r}")
            source = source.replace(repair["old"], repair["new"])
    return [
        {"label": f"{work['short_title']}, q. {parsed['locator']}", **parsed}
        for parsed in parse_catechism(source)
    ]


def bible_passages(folder: Path, work: dict) -> list[dict]:
    return parse_bible((folder / "source/bible.txt").read_text(encoding="utf-8"))


def summa_passages(folder: Path, work: dict) -> list[dict]:
    texts = {
        name: (folder / f"source/{name}.txt").read_text(encoding="utf-8")
        for name, _, _ in PARTS
    }
    return parse_summa(texts, load_repairs(folder))


def council_passages(folder: Path, work: dict) -> list[dict]:
    page = (folder / "source/trentall.html").read_text(encoding="utf-8")
    return parse_trent(page, load_repairs(folder))


def summa_file(locator: str) -> str:
    return next(name for name, part, _ in PARTS if part == locator.split("/")[0])


# How to split each kind of work, and which file each passage goes in.
READERS = {
    "catechism": (catechism_passages, lambda locator: "passages"),
    "scripture": (bible_passages, lambda locator: locator.split("/")[0]),
    "theologian": (summa_passages, summa_file),
    "council": (council_passages, lambda locator: "passages"),
}


def build(folder: Path) -> dict[str, str]:
    """Return the work's passages files by name, with one JSON object per line."""
    work = load_work(folder)
    require(work["kind"] in READERS, f"work.toml: no reader for {work['kind']} yet")
    read, file_stem = READERS[work["kind"]]
    passages = {}
    for parsed in read(folder, work):
        locator = parsed.pop("locator")
        require(locator not in passages, f"passage {locator} appears twice")
        passages[locator] = {
            "id": f"{work['id']}/{locator}",
            **parsed,
            "corrected": False,
            "notes": [],
        }

    def tables(name: str) -> list[dict]:
        text = (folder / f"{name}.toml").read_text(encoding="utf-8")
        tables = tomllib.loads(text)
        require(tables.keys() == {name}, f"{name}.toml: expected only {name}")
        return tables[name]

    apply_corrections(passages, tables("corrections"))
    if (folder / "source/questions.txt").exists():
        # Brackets are remarks by a transcriber or reprint, or our own markers.
        # The old Bible printing has its own, such as "[1 Kings 21.]".
        for locator, passage in passages.items():
            text = passage["question"] + passage["answer"]
            remark = re.search(r"[\[\]]", text)
            require(not remark, f"passage {locator}: bracketed remark")
    attach_notes(passages, tables("notes"))
    files: dict[str, str] = {}
    for locator, passage in passages.items():
        name = f"{file_stem(locator)}.jsonl"
        line = json.dumps(passage, ensure_ascii=False) + "\n"
        files[name] = files.get(name, "") + line
    return files


def read_built(folder: Path) -> dict[str, str]:
    paths = sorted((folder / "passages").glob("*"))
    return {path.name: path.read_text(encoding="utf-8") for path in paths}


def main(arguments: list[str]) -> int:
    if arguments not in ([], ["--check"]):
        print(__doc__, file=sys.stderr)
        return 2
    failed = False
    for record in sorted(LIBRARY.glob("*/work.toml")):
        folder = record.parent
        try:
            files = build(folder)
        except (ValueError, KeyError, OSError) as error:
            print(f"{folder.name}: {error}", file=sys.stderr)
            failed = True
            continue
        if not arguments:
            (folder / "passages").mkdir(exist_ok=True)
            for name, text in files.items():
                (folder / "passages" / name).write_text(text, encoding="utf-8")
        if read_built(folder) != files:
            print(f"{folder.name}: passages are out of date", file=sys.stderr)
            failed = True
            continue
        count = sum(text.count("\n") for text in files.values())
        print(f"{folder.name}: {count} passages")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
