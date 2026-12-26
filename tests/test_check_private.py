"""Checks that private things are noticed before they are pushed."""

import subprocess
from pathlib import Path

import check_private
import pytest

FIXTURES = Path(__file__).resolve().parent / "fixtures/items"


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("Nothing to see.", None),
        ("me@mail.com", "an email address"),
        ("https://github.com/ChristwardAI/benchmark-questions", "private work"),
        ("https://github.com/ChristwardAI/christward/pull/1", "private work"),
        ("https://github.com/ChristwardAI/christward-open", None),
        ("https://www.Vatican.va/x", "the Vatican website"),
        ("see fake-doctrine", "the id of a private question"),
        ("So, what color is the example teapot now?", "words in a row"),
    ],
)
def test_private_things_are_found(tmp_path: Path, text: str, found: str | None) -> None:
    (tmp_path / "page.md").write_text(text, encoding="utf-8")
    out = check_private.problems(tmp_path, FIXTURES, ["page.md"])
    assert len(out) == (found is not None)
    assert found is None or found in out[0]


def test_new_files_are_checked_too(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text("ignored.md")
    (tmp_path / "ignored.md").write_text("x")
    (tmp_path / "new.md").write_text("x")
    assert sorted(check_private.files_in(tmp_path)) == [".gitignore", "new.md"]
