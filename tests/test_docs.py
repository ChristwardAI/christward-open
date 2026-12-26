"""Checks that the documentation is consistent with itself."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MARKDOWN = sorted(
    path
    for path in ROOT.rglob("*.md")
    if not any(part.startswith(".") for part in path.relative_to(ROOT).parts)
)
DECISIONS = sorted((ROOT / "docs/decisions").glob("[0-9]*.md"))
LINK = re.compile(r"\]\(([^)\s]+)\)")
HEADING = re.compile(r"^#+ +(.+)$", re.MULTILINE)


def anchors(text: str) -> set[str]:
    """Return the anchors GitHub gives to a file's plain-text headings."""
    return {
        re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")
        for heading in HEADING.findall(text)
    }


def disclaimer(path: Path) -> str:
    quotes = [
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.startswith("> ")
    ]
    assert len(quotes) == 1, f"expected one quoted disclaimer in {path.name}"
    return quotes[0]


@pytest.mark.parametrize("path", MARKDOWN, ids=lambda p: str(p.relative_to(ROOT)))
def test_internal_links_resolve(path: Path) -> None:
    for link in LINK.findall(path.read_text(encoding="utf-8")):
        if link.startswith(("http://", "https://", "mailto:")):
            continue
        name, _, anchor = link.partition("#")
        target = (path.parent / name).resolve() if name else path
        assert target.exists(), f"broken link: {link}"
        if anchor:
            assert anchor in anchors(target.read_text(encoding="utf-8")), (
                f"broken anchor: {link}"
            )


@pytest.mark.parametrize("path", MARKDOWN, ids=lambda p: str(p.relative_to(ROOT)))
def test_no_links_to_the_vatican_website(path: Path) -> None:
    """Its terms require written permission to link. Cite the text by name instead."""
    assert "vatican.va" not in path.read_text(encoding="utf-8").lower()


def test_readme_and_overview_share_the_disclaimer() -> None:
    text = disclaimer(ROOT / "README.md")
    assert text == disclaimer(ROOT / "docs/overview.md")
    assert "not affiliated with or approved by the Catholic Church" in text


@pytest.mark.parametrize("path", DECISIONS, ids=lambda p: p.name)
def test_decision_status_matches_the_index(path: Path) -> None:
    status = re.search(
        r"^Status: (proposed|accepted|rejected)$",
        path.read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    assert status, "needs a 'Status:' line reading proposed, accepted or rejected"
    index = (path.parent / "README.md").read_text(encoding="utf-8")
    assert re.search(
        rf"\]\({re.escape(path.name)}\) \| {status[1]} \|", index
    ), "missing from the index, or listed there with another status"
