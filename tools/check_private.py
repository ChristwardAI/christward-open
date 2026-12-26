"""Looks for private things in files that are, or will be, public.

    uv run python tools/check_private.py ITEMS [FOLDER]

ITEMS is the private `items/` folder. FOLDER is this repository unless you name another.
Run it before every push, because anything pushed here is public at once. It names the
files with a problem but never repeats a question. It can't tell when a text hints at
the subject of a question, so a reader still has to look for that.
"""

import argparse
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRIVATE = {
    "an email address": re.compile(r"[\w.+-]+@(?!example\.)[\w-]+\.[a-z]{2,}", re.I),
    "a link to private work": re.compile(
        r"cmsg_|claude\.ai/(?:code|artifact)|/mnt/project-files|/Users/\w"
        r"|github\.com/christwardai/(?:christward\b(?!-open)|benchmark-questions)",
        re.IGNORECASE,
    ),
}
WORDS_IN_A_ROW = 6
# These name what they look for.
MAY_NAME_PRIVATE_PLACES = {"tools/check_private.py", "tests/test_check_private.py"}
MAY_NAME_THE_VATICAN_SITE = MAY_NAME_PRIVATE_PLACES | {
    "benchmark/validate.py",
    "tests/test_benchmark_items.py",
    "tests/test_docs.py",
}


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def runs(text: str) -> set[tuple[str, ...]]:
    """Return every run of WORDS_IN_A_ROW words."""
    found = words(text)
    return {
        tuple(found[i : i + WORDS_IN_A_ROW])
        for i in range(len(found) - WORDS_IN_A_ROW + 1)
    }


def problems(folder: Path, items: Path, names: list[str]) -> list[str]:
    """List what should stay private in the named files, without quoting questions."""
    ids, questions = [], set()
    for path in sorted(items.glob("*.toml")):
        ids.append(path.stem)
        questions |= runs(tomllib.loads(path.read_text(encoding="utf-8"))["question"])
    if not ids:
        raise SystemExit(f"no items in {items}")
    # Ids of one word, such as a plain topic, would match ordinary text.
    named = [re.escape(i) for i in ids if "-" in i]
    an_id = re.compile(rf"(?<![\w-])(?:{'|'.join(named)})(?![\w-])") if named else None
    out = []
    for name in sorted(names):
        text = (folder / name).read_text(encoding="utf-8")
        if name not in MAY_NAME_PRIVATE_PLACES:
            out += [
                f"{name}: {what}" for what, look in PRIVATE.items() if look.search(text)
            ]
        if name not in MAY_NAME_THE_VATICAN_SITE and "vatican.va" in text.lower():
            out.append(f"{name}: a link to the Vatican website")
        if an_id and an_id.search(text):
            out.append(f"{name}: the id of a private question")
        # Some questions quote the Bible, and so do the library's texts.
        a_library_text = {"passages", "source"} & set(Path(name).parts)
        if not a_library_text and questions & runs(text):
            out.append(f"{name}: {WORDS_IN_A_ROW} words in a row from a private question")
    return out


def files_in(repository: Path) -> list[str]:
    """Return the files Git knows, and new ones it would add."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=repository, check=True, capture_output=True, text=True,
    ).stdout  # fmt: skip
    return [n for n in listed.split("\0") if n and (repository / n).is_file()]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("items", type=Path)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT)
    options = parser.parse_args()
    found = problems(options.folder, options.items, files_in(options.folder))
    print("\n".join(found) or "Nothing private found.")
    return bool(found)


if __name__ == "__main__":
    sys.exit(main())
