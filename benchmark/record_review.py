"""Marks items as reviewed by the founder and records their fingerprints.

Run from the repository root, only for items the founder has said he reviewed:
uv run python benchmark/record_review.py FOLDER COMMIT ITEM_ID [ITEM_ID ...]

FOLDER holds the items, in a clone of their repository. COMMIT is the full id of
the commit on GitHub that the founder was looking at. The script refuses an item that
differs from it.

The founder's merge is the sign-off. See docs/decisions/0002-founder-reviewed.md.
"""

import re
import subprocess
import sys
import tomllib
from pathlib import Path

import validate

HEADER = """\
# Items the founder has reviewed, with a fingerprint of the version he reviewed.
# Written by record_review.py. Only the founder's merge makes an entry valid.
"""
COMMIT = re.compile(r"[0-9a-f]{40}")
STATUS = re.compile(r"""^\s*review_status\s*=\s*["'](source-checked)["']""", re.MULTILINE)


def git(folder: Path, *arguments: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(folder), *arguments],
        capture_output=True,
        check=True,
        encoding="utf-8",
    )
    return result.stdout


def text_at(commit: str, path: Path) -> str | None:
    """Return the file as it was in the commit, if it was there."""
    try:
        return git(path.parent, "show", f"{commit}:./{path.name}")
    except subprocess.CalledProcessError:
        return None


def mark_reviewed(text: str) -> str | None:
    """Return the text with only the item's review status changed."""
    expected = tomllib.loads(text) | {"review_status": "founder-reviewed"}
    for match in STATUS.finditer(text):
        new = text[: match.start(1)] + "founder-reviewed" + text[match.end(1) :]
        # The same line inside a longer piece of text would parse differently.
        if tomllib.loads(new) == expected:
            return new
    return None


def record(commit: str, ids: list[str], folder: Path) -> list[str]:
    """Mark the items and record them. Change nothing if a check fails."""
    if not COMMIT.fullmatch(commit):  # A branch name could move after his review.
        return [f"'{commit}' is not a full commit id"]
    errors = [
        f"{name}: {error}"
        for name, problems in validate.check_folder(folder).items()
        for error in problems
    ]
    if errors:
        return errors
    try:
        git(folder, "fetch", "--quiet", "origin", "+refs/heads/*:refs/remotes/origin/*")
        on_github = git(folder, "branch", "--remotes", "--contains", commit)
    except (OSError, subprocess.CalledProcessError):
        return [f"could not find {commit} on GitHub"]
    if not on_github:
        return [f"{commit} is not on any branch on GitHub"]

    items = {path.stem: path for path in folder.glob("*.toml")}
    texts = {}
    for name in ids:
        if name not in items:
            errors.append(f"{name}: no such item")
            continue
        text = items[name].read_text(encoding="utf-8")
        if tomllib.loads(text)["review_status"] != "source-checked":
            errors.append(f"{name}: is not 'source-checked'")
        elif text != text_at(commit, items[name]):
            errors.append(f"{name}: differs from the version the founder reviewed")
        elif (marked := mark_reviewed(text)) is None:
            errors.append(f"{name}: could not find its review_status line")
        else:
            texts[items[name]] = marked
    if errors:
        return errors

    reviews = validate.load_reviews(folder)
    for path, text in texts.items():
        path.write_text(text, encoding="utf-8")
        reviews[path.stem] = validate.fingerprint(path)
    lines = [f'{name} = "{value}"\n' for name, value in sorted(reviews.items())]
    record_file = folder.resolve().parent / validate.REVIEWS
    record_file.write_text(HEADER + "".join(lines), encoding="utf-8")
    return []


def main(arguments: list[str]) -> int:
    if len(arguments) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    folder, commit, *ids = arguments
    errors = record(commit, ids, Path(folder))
    print("\n".join(errors) if errors else f"recorded: {', '.join(ids)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
