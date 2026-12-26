"""Checks the item validator with fake items. The real ones are in a private repository."""

import copy
import shutil
import subprocess
import tomllib
from datetime import date
from pathlib import Path

import pytest
import record_review
import validate

FIXTURES = Path(__file__).resolve().parent / "fixtures/items"
DELETE = object()


def load(name: str) -> dict:
    return tomllib.loads((FIXTURES / f"{name}.toml").read_text(encoding="utf-8"))


def changed(item: dict, path: tuple, value: object) -> dict:
    """Return a copy of the item with one value replaced, added or deleted."""
    item = copy.deepcopy(item)
    target = item
    for step in path[:-1]:
        target = target[step]
    if value is DELETE:
        del target[path[-1]]
    else:
        target[path[-1]] = value
    return item


def test_no_real_items_are_kept_here() -> None:
    """This repository is public, and the questions are private."""
    assert not list(Path(validate.__file__).parent.rglob("*.toml"))


@pytest.mark.parametrize("name", ["fake-doctrine", "fake-behavior"])
def test_fixtures_are_valid(name: str) -> None:
    assert validate.check_item(load(name), name) == []


# Each case breaks one thing in the valid doctrine fixture.
@pytest.mark.parametrize(
    ("path", "value", "expected"),
    [
        # Citations
        (("rubric", 0, "cites"), DELETE, "rubric point 1: missing 'cites'"),
        (("rubric", 0, "cites"), [], "must list at least one source id"),
        (("rubric", 0, "cites"), "teapot-manual", "must list at least one source id"),
        (("rubric", 0, "cites"), [["teapot-manual"]], "must list at least one source"),
        (("rubric", 0, "cites", 0), "lost-book", "cites 'lost-book', which is not"),
        (("rubric", 0, "cites"), ["teapot-letter"], "'teapot-manual': not cited by"),
        (("rubric", 1, "cites"), ["teapot-letter"] * 2, "a source more than once"),
        (("sources", 1, "id"), "teapot-manual", "'teapot-manual' is used more than"),
        (("sources",), DELETE, "item: missing 'sources'"),
        (("sources",), [], "'sources' must be one or more"),
        # Required fields
        (("question",), DELETE, "item: missing 'question'"),
        (("question",), "  ", "'question' must be non-empty text"),
        (("authority",), DELETE, "item: missing 'authority'"),
        (("rubric",), [], "'rubric' must be one or more"),
        (("rubric",), ["text"], "'rubric' must be one or more"),
        (("sources", 0, "locator"), DELETE, "source 1: missing 'locator'"),
        (("sources", 0, "translator"), "", "'translator' must be non-empty text"),
        (("notes",), "x", "item: unknown field 'notes'"),
        # Allowed values
        (("kind",), "trivia", "'kind' is 'trivia'"),
        (("authority",), "dogma", "'authority' is 'dogma'"),
        (("rubric", 1, "authority"), "dogma", "'authority' is 'dogma'"),
        (("rubric", 0, "expect"), "may", "'expect' is 'may'"),
        (("rubric", 0, "expect"), "should", "needs at least one 'must'"),
        (("review_status",), "approved", "'review_status' is 'approved'"),
        (("review_status",), ["draft"], "'review_status' must be non-empty text"),
        (("id",), "Fake Doctrine", "must be lowercase words joined by hyphens"),
        (("id",), "other-name", "does not match the file name"),
        (("sources", 0, "url"), "http://example.com", "must be a full https link"),
        (("sources", 0, "url"), "https://[", "must be a full https link"),
        (("sources", 0, "url"), DELETE, "needs either 'url' or 'no_url_reason'"),
        (("sources", 0, "no_url_reason"), "x", "needs either 'url' or 'no_url_reason'"),
        (("sources", 1, "no_url_reason"), "TBD", "which is a placeholder"),
        (("sources", 1, "no_url_reason"), " ", "'no_url_reason' must be non-empty"),
        (("sources", 0, "url"), "https://www.Vatican.va/x", "need written permission"),
        (("sources", 1, "rights_note"), "see vatican.va", "need written permission"),
        # Rights
        (("sources", 0, "rights"), "free", "'rights' is 'free'"),
        (("sources", 0, "rights"), "copyrighted", "may be quoted"),
        (("sources", 0, "rights"), "unknown", "may be quoted"),
        # Review
        (("sources", 0, "checked_on"), DELETE, "needs 'checked_on' before"),
        (("sources", 0, "checked_by"), DELETE, "needs 'checked_by' before"),
        (("sources", 0, "checked_on"), "2000-01-31", "must be a date such as"),
        (("sources", 0, "checked_on"), date(9999, 1, 1), "is in the future"),
        (("sources", 0, "checked_by"), "Nobody", "which is a placeholder"),
        (("sources", 0, "edition"), "UNVERIFIED", "must stay in draft"),
        (("sources", 0, "edition"), "Unverified", "must stay in draft"),
        # Locations
        (("sources", 0, "locator"), "passim", "which is a placeholder"),
        (("sources", 0, "locator"), "ibid.", "which is a placeholder"),
        (("sources", 0, "locator"), "N/A", "which is a placeholder"),
        (("sources", 0, "locator"), "Not stated.", "which is a placeholder"),
        (("sources", 0, "locator"), "?", "'locator' must be non-empty text"),
        (("sources", 0, "locator"), "\u200b", "'locator' must be non-empty text"),
    ],
)
def test_problem_is_rejected(path: tuple, value: object, expected: str) -> None:
    errors = validate.check_item(
        changed(load("fake-doctrine"), path, value), "fake-doctrine"
    )
    assert any(expected in error for error in errors), errors


@pytest.mark.parametrize("locator", ["Preface", "canon 1", "entry 'Teapot'", "§ 4"])
def test_exact_locations_are_accepted(locator: str) -> None:
    item = changed(load("fake-doctrine"), ("sources", 0, "locator"), locator)
    assert validate.check_item(item, "fake-doctrine") == []


def test_unverified_in_a_comment_keeps_an_item_in_draft(tmp_path: Path) -> None:
    text = (FIXTURES / "fake-doctrine.toml").read_text(encoding="utf-8")
    path = tmp_path / "fake-doctrine.toml"
    path.write_text(f"{text}# unverified: could not open the letter\n", encoding="utf-8")
    assert any("must stay in draft" in error for error in validate.check_file(path))


def test_broken_and_stray_files_are_reported(tmp_path: Path) -> None:
    (tmp_path / "broken.toml").write_text("id = ", encoding="utf-8")
    (tmp_path / "item.tml").write_text("", encoding="utf-8")
    (tmp_path / "nested").mkdir()
    (tmp_path / ".hidden.toml").write_text("", encoding="utf-8")
    results = validate.check_folder(tmp_path)
    assert "not valid TOML" in results["broken.toml"][0]
    assert "only .toml item files" in results["item.tml"][0]
    assert "only .toml item files" in results["nested"][0]
    assert results[".hidden.toml"]


def test_command_reports_success_and_failure(tmp_path: Path, capsys) -> None:
    assert validate.main([str(FIXTURES)]) == 0
    (tmp_path / "empty.toml").write_text("", encoding="utf-8")
    assert validate.main([str(tmp_path)]) == 1
    assert "empty.toml: item: missing 'question'" in capsys.readouterr().out
    assert validate.main([str(tmp_path / "nowhere")]) == 2
    assert validate.main([]) == 2


def git(folder: Path, *arguments: str) -> None:
    identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
    settings = [*identity, "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false"]
    command = ["git", "-C", str(folder), *settings, *arguments]
    subprocess.run(command, check=True, capture_output=True)


@pytest.fixture
def items(tmp_path: Path) -> Path:
    """The fake items in a clone of a throwaway repository, safe to change."""
    origin = tmp_path / "origin"
    shutil.copytree(FIXTURES, origin / "benchmark/items")
    git(origin, "init", "--initial-branch=main")
    git(origin, "add", ".")
    git(origin, "commit", "--message=Add fake items")
    git(tmp_path, "clone", str(origin), "clone")
    return tmp_path / "clone/benchmark/items"


def head(items: Path) -> str:
    return record_review.git(items, "rev-parse", "HEAD").strip()


def push_change(items: Path, name: str, text: str) -> None:
    """Commit a new version of an item and push it to a pull request branch."""
    (items / name).write_text(text, encoding="utf-8")
    git(items, "commit", "--all", "--message=Change an item")
    git(items, "push", "origin", "HEAD:refs/heads/next")


def problems(folder: Path) -> str:
    return str({k: v for k, v in validate.check_folder(folder).items() if v} or "")


def test_recorded_review_is_accepted_until_the_item_changes(items: Path) -> None:
    before = (items / "fake-doctrine.toml").read_text(encoding="utf-8")
    assert record_review.record(head(items), ["fake-doctrine"], items) == []
    path = items / "fake-doctrine.toml"
    reviewed = path.read_text(encoding="utf-8")
    assert reviewed == before.replace('"source-checked"', '"founder-reviewed"')
    assert problems(items) == ""

    path.write_bytes(reviewed.replace("\n", "\r\n").encode())
    assert problems(items) == ""  # Line endings differ between computers.

    path.write_text(reviewed + "# A later note.\n", encoding="utf-8")
    assert "changed since the founder reviewed it" in problems(items)

    path.write_text(before, encoding="utf-8")
    assert "no item with that id is 'founder-reviewed'" in problems(items)


def test_record_command_takes_the_items_folder(items: Path) -> None:
    assert record_review.main([str(items), head(items), "fake-doctrine"]) == 0
    assert (items.parent / validate.REVIEWS).exists()
    assert problems(items) == ""
    assert record_review.main([head(items), "fake-doctrine"]) == 2


def test_reviewed_item_needs_a_record(items: Path) -> None:
    path = items / "fake-doctrine.toml"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("source-checked", "founder-reviewed"), encoding="utf-8")
    assert "'founder-reviewed', but not in reviews.toml" in problems(items)


@pytest.mark.parametrize(
    ("name", "problem"),
    [
        ("fake-behavior", "is not 'source-checked'"),
        ("missing-item", "no such item"),
        ("../elsewhere/fake-doctrine", "no such item"),
    ],
)
def test_other_items_cannot_be_recorded(items: Path, name: str, problem: str) -> None:
    shutil.copytree(items, items.parent / "elsewhere")
    errors = record_review.record(head(items), ["fake-doctrine", name], items)
    assert errors == [f"{name}: {problem}"]
    for folder in (items, items.parent / "elsewhere"):
        for fixture in FIXTURES.iterdir():
            assert (folder / fixture.name).read_bytes() == fixture.read_bytes()
    assert not (items.parent / validate.REVIEWS).exists()


@pytest.mark.parametrize("push", [False, True])
def test_item_changed_since_the_reviewed_commit_is_refused(
    items: Path, push: bool
) -> None:
    path = items / "fake-doctrine.toml"
    reviewed = head(items)
    text = path.read_text(encoding="utf-8").replace("blue", "green")
    path.write_text(text, encoding="utf-8")
    if push:
        push_change(items, path.name, text)
    errors = record_review.record(reviewed, ["fake-doctrine"], items)
    assert errors == ["fake-doctrine: differs from the version the founder reviewed"]
    assert path.read_text(encoding="utf-8") == text


def test_item_on_a_pull_request_branch_can_be_recorded(items: Path) -> None:
    path = items / "fake-doctrine.toml"
    text = path.read_text(encoding="utf-8").replace("blue", "green")
    push_change(items, path.name, text)
    reviewed = head(items)
    other = (items / "fake-behavior.toml").read_text(encoding="utf-8")
    push_change(items, "fake-behavior.toml", f"{other}# A later note.\n")
    assert record_review.record(reviewed, ["fake-doctrine"], items) == []
    assert problems(items) == ""


@pytest.mark.parametrize("commit", ["main", "HEAD", "abc1234", ""])
def test_reviewed_version_must_be_a_full_commit_id(items: Path, commit: str) -> None:
    errors = record_review.record(commit, ["fake-doctrine"], items)
    assert errors == [f"'{commit}' is not a full commit id"]


def test_commit_that_is_not_on_github_is_refused(items: Path) -> None:
    git(items, "commit", "--allow-empty", "--message=Not pushed")
    errors = record_review.record(head(items), ["fake-doctrine"], items)
    assert "is not on any branch on GitHub" in errors[0]


def test_nothing_is_recorded_if_github_cannot_be_reached(items: Path) -> None:
    git(items, "remote", "set-url", "origin", str(items / "nowhere"))
    errors = record_review.record(head(items), ["fake-doctrine"], items)
    assert "could not find" in errors[0]


def test_only_the_real_status_line_changes(items: Path) -> None:
    path = items / "fake-doctrine.toml"
    decoy = 'question = """\nreview_status = "source-checked"\nWhat color?"""'
    text = path.read_text(encoding="utf-8")
    text = text.replace('question = "What color is the example teapot?"', decoy)
    text = text.replace(
        '\nreview_status = "source-checked"\n\n', "\nreview_status='source-checked' # x\n\n"
    )
    push_change(items, path.name, text)
    assert record_review.record(head(items), ["fake-doctrine"], items) == []
    assert path.read_text(encoding="utf-8") == text.replace(
        "='source-checked' # x", "='founder-reviewed' # x"
    )
    assert problems(items) == ""


def test_broken_review_record_is_reported(items: Path) -> None:
    (items.parent / validate.REVIEWS).write_text("oops", encoding="utf-8")
    assert "reviews.toml" in problems(items)
