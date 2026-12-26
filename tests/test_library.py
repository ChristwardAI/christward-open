"""Checks the document library's build script and the texts it has built."""

import json
import shutil
import tomllib
from collections import Counter
from pathlib import Path

import build
import pytest
from bible import BOOKS, modern_psalm, parse_bible, slug
from summa import SummaError, parse_summa

LIBRARY = Path(__file__).resolve().parent.parent / "library"
WORKS = sorted(path.parent for path in LIBRARY.glob("*/work.toml"))
CATECHISM = LIBRARY / "baltimore-2"
CATECHISM_3 = LIBRARY / "baltimore-3"
BIBLE = LIBRARY / "douay-rheims"
SUMMA = LIBRARY / "summa"


def read_passages(folder: Path) -> list[dict]:
    files = build.read_built(folder).values()
    return [json.loads(line) for text in files for line in text.splitlines()]


@pytest.fixture
def copy(tmp_path: Path) -> Path:
    return shutil.copytree(CATECHISM, tmp_path / CATECHISM.name)


def replace(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


@pytest.mark.parametrize("folder", WORKS, ids=lambda p: p.name)
def test_passages_match_their_source(folder: Path) -> None:
    same = build.read_built(folder) == build.build(folder)
    assert same, "run: uv run python library/build.py"


@pytest.mark.parametrize("folder", WORKS, ids=lambda p: p.name)
def test_no_distributor_text_is_left(folder: Path) -> None:
    for path in [*folder.glob("source/*"), *folder.glob("passages/*")]:
        assert "gutenberg" not in path.read_text(encoding="utf-8").lower()


def test_ids_are_unique() -> None:
    ids = [passage["id"] for folder in WORKS for passage in read_passages(folder)]
    assert ids
    assert len(ids) == len(set(ids))


def test_catechism_is_complete() -> None:
    passages = read_passages(CATECHISM)
    assert [p["id"] for p in passages] == [f"baltimore-2/{n}" for n in range(1, 422)]
    lessons = list(dict.fromkeys(p["section"]["number"] for p in passages))
    assert lessons == list(range(1, 38))


def test_catechism_has_the_old_fasting_rule_with_a_note() -> None:
    passage = read_passages(CATECHISM)[256]
    assert "from midnight" in passage["answer"]
    assert "1977" not in passage["answer"]
    assert passage["corrected"]
    assert "can. 919" in passage["notes"][0]["source"]["locator"]


def test_catechism_3_is_complete() -> None:
    passages = read_passages(CATECHISM_3)
    assert [p["id"] for p in passages] == [f"baltimore-3/{n}" for n in range(1, 1401)]
    lessons = list(dict.fromkeys(p["section"]["number"] for p in passages))
    assert lessons == [None, *range(1, 38)]


def test_catechism_3_repeats_all_of_number_2_with_the_same_notes() -> None:
    # Search shows only No. 2 for these, so a note on one must be on the other.
    originals = {p["id"]: p for p in read_passages(CATECHISM)}
    copies = [p for p in read_passages(CATECHISM_3) if "also_in" in p]
    assert [p["also_in"] for p in copies] == list(originals)
    for passage in copies:
        original = originals[passage["also_in"]]
        sources = [
            # One note names its own question, which has another number in each.
            sorted(
                (n["source"]["title"], n["source"]["locator"], n["text"].replace("1354", "401"))
                for n in p["notes"]
            )
            for p in (passage, original)
        ]
        assert sources[0] == sources[1], passage["id"]


@pytest.mark.parametrize("number", [901, 905, 906, 907, 1338, 1339, 1341, 1344])
def test_catechism_3_has_the_old_fasting_rules_with_a_note(number: int) -> None:
    passage = read_passages(CATECHISM_3)[number - 1]
    assert "one hour" not in passage["answer"]
    assert passage["corrected"]
    assert passage["notes"] or number == 1341


def test_catechism_3_misprints_are_corrected() -> None:
    passages = read_passages(CATECHISM_3)
    assert passages[1145]["answer"].startswith("The first Commandment may be broken")
    assert "who put a firm belief" in passages[555]["question"]


def test_catechism_3_format() -> None:
    text = (
        "THE CONFITEOR.\n\n\nQ. 1. What does\nit mean?\nA. I confess.\n\n"
        "LESSON FIRST.\nON THE END OF MAN.\n\n\nQ. 2. {1} Who?\n"
        "A. These are:\n\n(1) God\n    alone; and (2) no\n(3) other.\n"
    )
    assert build.parse_catechism(text) == [
        {
            "locator": "1",
            "section": {"number": None, "title": "THE CONFITEOR"},
            "question": "What does it mean?",
            "answer": "I confess.",
        },
        {
            "locator": "2",
            "section": {"number": 1, "title": "ON THE END OF MAN"},
            "question": "Who?",
            "answer": "These are:\n(1) God alone; and (2) no\n(3) other.",
            "also_in": "baltimore-2/1",
        },
    ]


@pytest.fixture(scope="module")
def bible() -> dict[str, dict]:
    return {p["id"].removeprefix("douay-rheims/"): p for p in read_passages(BIBLE)}


def test_bible_has_every_book_chapter_and_verse(bible: dict[str, dict]) -> None:
    chapters: dict[tuple[str, int], list[int]] = {}
    for locator, passage in bible.items():
        if passage["kind"] == "verse":
            book, chapter, verse = locator.split("/")
            chapters.setdefault((book, int(chapter)), []).append(int(verse))
    books = [book for book, chapter in chapters if chapter == 1]
    assert sorted(books) == sorted(slug(book) for book in BOOKS)
    assert len(books) == 73
    assert len(chapters) == 1334
    for book in books:
        numbers = [chapter for name, chapter in chapters if name == book]
        assert numbers == list(range(1, len(numbers) + 1)), book
    # In the Vulgate these two Psalms continue the numbering of the one before.
    first_verse = {("psalms", 115): 10, ("psalms", 147): 12}
    for place, verses in chapters.items():
        start = first_verse.get(place, 1)
        assert verses == list(range(start, start + len(verses))), place


def test_bible_has_the_expected_number_of_each_kind(bible: dict[str, dict]) -> None:
    # An unrecognized line becomes a note, so a change here needs a look.
    assert Counter(p["kind"] for p in bible.values()) == {
        "verse": 35804,
        "editor-note": 1771,
        "chapter-summary": 1296,
        "introduction": 71,
        "title": 34,
        "prologue": 2,
    }


def test_bible_keeps_scripture_apart_from_the_editor(bible: dict[str, dict]) -> None:
    for locator, passage in bible.items():
        if passage["kind"] in {"verse", "title", "prologue"}:
            assert "...." not in passage["text"], locator
            assert not passage["label"].startswith("Editor's"), locator
        else:
            assert passage["label"].startswith("Editor's"), locator


@pytest.mark.parametrize(
    ("locator", "start"),
    [
        ("proverbs/12/12", "The desire of the wicked"),
        ("psalms/9/22", "Why, O Lord"),
        ("psalms/113/9", "Not to us, O Lord"),
        ("john/6/17", "And when they had gone up into a ship"),
        ("psalms/110/title", "Alleluia."),
        ("lamentations/prologue", "And it came to pass"),
        ("jude/1/25", "To the only God our Saviour"),
    ],
)
def test_bible_passages_are_in_the_right_place(
    bible: dict[str, dict], locator: str, start: str
) -> None:
    assert bible[locator]["text"].startswith(start)


@pytest.mark.parametrize(
    ("psalm", "verse", "modern"),
    [
        (8, 1, "8"), (9, 21, "9"), (9, 22, "10"), (9, None, "9-10"), (22, 1, "23"),
        (113, 8, "114"), (113, 9, "115"), (114, 1, "116"), (115, 10, "116"),
        (145, 1, "146"), (146, 1, "147"), (147, 12, "147"), (148, 1, "148"),
    ],
)  # fmt: skip
def test_modern_psalm_numbers(psalm: int, verse: int | None, modern: str) -> None:
    assert modern_psalm(psalm, verse) == modern


def test_verse_under_the_wrong_chapter_is_refused() -> None:
    with pytest.raises(ValueError, match="Ruth 1: verse 2:1"):
        parse_bible("THE BOOK OF RUTH\n\nRuth Chapter 1\n\n2:1. And her husband.")


@pytest.fixture(scope="module")
def summa() -> dict[str, dict]:
    return {p["id"].removeprefix("summa/"): p for p in read_passages(SUMMA)}


def test_summa_has_every_question_and_article(summa: dict[str, dict]) -> None:
    # Each question has an introduction, and each article an objection or answer.
    questions: dict[str, list[int]] = {}
    articles: dict[tuple[str, int], list[int]] = {}
    for passage in summa.values():
        where = passage["section"]
        part, question, article = where["part"], where["question"], where["article"]
        if passage["kind"] == "introduction" and question:
            questions.setdefault(part, []).append(question)
        elif article:
            numbers = articles.setdefault((part, question), [])
            if article not in numbers:
                numbers.append(article)
    last = {"I": 119, "I-II": 114, "II-II": 189, "III": 90}
    assert questions == {part: list(range(1, n + 1)) for part, n in last.items()}
    assert len(articles) == 512
    for place, numbers in articles.items():
        assert numbers == list(range(1, len(numbers) + 1)), place
    count: Counter[str] = Counter()
    for (part, _), numbers in articles.items():
        count[part] += len(numbers)
    assert count == {"I": 584, "I-II": 619, "II-II": 917, "III": 549}


def test_summa_has_the_expected_number_of_each_kind(summa: dict[str, dict]) -> None:
    assert Counter(p["kind"] for p in summa.values()) == {
        "objection": 8830,
        "reply": 8385,
        "answer": 2667,
        "on-the-contrary": 2634,
        "editor-note": 1360,
        "introduction": 515,
    }


@pytest.mark.parametrize(
    ("locator", "label", "start"),
    [
        (
            "1/2/3/objection-1",
            "ST I, q. 2, a. 3, objection 1",
            "It seems that God does not exist",
        ),
        (
            "1/2/3/answer",
            "ST I, q. 2, a. 3, answer",
            "I answer that, The existence of God can be proved in five ways",
        ),
        (
            "1/80/2/reply-3",
            "ST I, q. 80, a. 2, reply to objection 3",
            "As the Philosopher says",
        ),
        (
            "1-2/94/2/answer",
            "ST I-II, q. 94, a. 2, answer",
            "I answer that, As stated above (Q. 91, A. 3), the precepts",
        ),
        (
            "2-2/64/7/on-the-contrary",
            "ST II-II, q. 64, a. 7, on the contrary",
            "On the contrary, It is written (Ex. 22:2)",
        ),
        (
            "3/19/1/objection-5",
            "ST III, q. 19, a. 1, objection 5",
            "Further, where there is one thing operated",
        ),
        (
            "3/27/2/answer",
            "ST III, q. 27, a. 2, answer",
            "I answer that, The sanctification of the Blessed Virgin",
        ),
    ],
)
def test_summa_passages_are_in_the_right_place(
    summa: dict[str, dict], locator: str, label: str, start: str
) -> None:
    assert summa[locator]["label"] == label
    assert summa[locator]["text"].startswith(start)


def test_summa_objections_never_look_like_the_answer(summa: dict[str, dict]) -> None:
    for locator, passage in summa.items():
        name = locator.rsplit("/", 1)[1]
        if passage["kind"] in {"objection", "reply"}:
            assert name.startswith(passage["kind"] + "-"), locator
            assert "objection" in passage["label"], locator
        if passage["kind"] != "editor-note":
            assert "[*" not in passage["text"], locator


@pytest.mark.parametrize(
    "locator",
    ["3/27/2/answer", "1-2/81/3/answer", "2-2/11/3/answer", "2-2/64/2/answer"],
)
def test_summa_known_outdated_passages_have_notes(
    summa: dict[str, dict], locator: str
) -> None:
    assert summa[locator]["notes"]


def test_summa_repair_that_does_not_fit_is_refused() -> None:
    texts = dict.fromkeys(("part-1", "part-1-2", "part-2-2", "part-3"), "")
    repair = {"part": "1", "old": "Reply Obj. 9", "new": "Reply Obj. 8"}
    with pytest.raises(SummaError, match="I: repair not found once"):
        parse_summa(texts, [repair])


def test_summa_objection_out_of_order_is_refused() -> None:
    text = (
        "QUESTION 1\n\nGOD\n\nFIRST ARTICLE [I, Q. 1, Art. 1]\n\n"
        "Whether God Exists?\n\nObjection 2: It seems not."
    )
    with pytest.raises(SummaError, match="objection 2 is out of order"):
        parse_summa({"part-1": text}, [])


@pytest.mark.parametrize("folder", WORKS, ids=lambda p: p.name)
def test_every_correction_changes_something(folder: Path) -> None:
    text = (folder / "corrections.toml").read_text(encoding="utf-8")
    for fix in tomllib.loads(text)["corrections"]:
        assert fix["old"] != fix["new"]


@pytest.mark.parametrize(
    ("file", "old", "new", "message"),
    [
        ("work.toml", 'language = "en"\n', "", "missing or unknown fields"),
        ("work.toml", '"public-domain"', '"unknown"', "only public-domain"),
        ("corrections.toml", "Where did", "Whence did", "old words not found once"),
        ("corrections.toml", 'passage = "44"', 'passage = "999"', "no such passage"),
        ("notes.toml", '"254"', '"999"', "no passage 999"),
        ("notes.toml", '"discipline"', '"custom"', "unknown authority"),
        ("notes.toml", '"source-checked"', '"founder-reviewed"', "unknown status"),
        ("notes.toml", '["167", "168"]', '"167"', "must be a list"),
        ("corrections.toml", "[[corrections]]", "[[correction]]", "expected only"),
        ("corrections.toml", "page = 10", 'page = "10"', "not a whole number"),
        ("source/questions.txt", "\n\n2. Q.", "\n\n[A remark.]\n\n2. Q.", "bracketed"),
        ("source/questions.txt", "2. Q. ", "1. Q. ", "appears twice"),
        ("source/questions.txt", "LESSON FIRST\n", "", "unrecognized text"),
    ],
)
def test_bad_files_are_refused(
    copy: Path, file: str, old: str, new: str, message: str
) -> None:
    replace(copy / file, old, new)
    with pytest.raises(build.LibraryError, match=message):
        build.build(copy)
