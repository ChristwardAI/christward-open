"""Checks the document library's build script and the texts it has built."""

import hashlib
import json
import re
import shutil
import tomllib
from collections import Counter
from itertools import pairwise
from pathlib import Path

import build
import pytest
from bible import BOOKS, modern_psalm, parse_bible, slug
from roman_catechism import CHAPTERS, RomanCatechismError, parse_roman_catechism
from summa import SummaError, parse_summa
from trent import TrentError, parse_trent

LIBRARY = Path(__file__).resolve().parent.parent / "library"
WORKS = sorted(path.parent for path in LIBRARY.glob("*/work.toml"))
CATECHISM = LIBRARY / "baltimore-2"
CATECHISM_3 = LIBRARY / "baltimore-3"
BIBLE = LIBRARY / "douay-rheims"
SUMMA = LIBRARY / "summa"
TRENT = LIBRARY / "trent"
ROMAN = LIBRARY / "roman-catechism"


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


@pytest.fixture(scope="module")
def trent() -> dict[str, dict]:
    return {p["id"].removeprefix("trent/"): p for p in read_passages(TRENT)}


def test_trent_source_is_the_page_as_downloaded() -> None:
    work = tomllib.loads((TRENT / "work.toml").read_text(encoding="utf-8"))
    page = (TRENT / "source/trentall.html").read_bytes()
    assert hashlib.sha256(page).hexdigest() == work["digital_copy"]["sha256"]


def test_trent_has_every_canon_and_chapter(trent: dict[str, dict]) -> None:
    found = Counter(
        (p["kind"], i.rsplit("/", 1)[0])
        for i, p in trent.items()
        if p["kind"] in ("canon", "chapter")
    )
    assert found == {
        ("canon", "5/original-sin"): 5,
        ("chapter", "5/reformation"): 2,
        ("chapter", "6/justification"): 16,
        ("canon", "6/justification"): 33,
        ("chapter", "6/reformation"): 5,
        ("canon", "7/sacraments"): 13,
        ("canon", "7/baptism"): 14,
        ("canon", "7/confirmation"): 3,
        ("chapter", "7/reformation"): 15,
        ("chapter", "13/eucharist"): 8,
        ("canon", "13/eucharist"): 11,
        ("chapter", "13/reformation"): 8,
        ("chapter", "14/penance"): 9,
        ("chapter", "14/extreme-unction"): 3,
        ("canon", "14/penance"): 15,
        ("canon", "14/extreme-unction"): 4,
        ("chapter", "14/reformation"): 14,
        ("chapter", "21/communion"): 4,
        ("canon", "21/communion"): 4,
        ("chapter", "21/reformation"): 9,
        ("chapter", "22/mass"): 9,
        ("canon", "22/mass"): 9,
        ("chapter", "22/reformation"): 11,
        ("chapter", "23/order"): 4,
        ("canon", "23/order"): 8,
        ("chapter", "23/reformation"): 18,
        ("canon", "24/matrimony"): 12,
        ("chapter", "24/reformation-of-marriage"): 10,
        ("chapter", "24/reformation"): 21,
        ("chapter", "25/regulars-and-nuns"): 22,
        ("chapter", "25/reformation"): 21,
    }
    assert len(trent) == 412
    assert {p["section"]["session"] for p in trent.values()} == {None, *range(1, 26)}


def test_trent_canons_are_marked_and_whole(trent: dict[str, dict]) -> None:
    for passage in trent.values():
        text = passage["text"]
        if passage["kind"] == "canon":
            assert text.startswith("If any one"), passage["id"]
            assert "let him be anathema" in text, passage["id"]
        else:
            assert not text.startswith("If any one saith"), passage["id"]


@pytest.mark.parametrize(
    ("locator", "words"),
    [
        ("6/justification/canon-9", "by faith alone the impious is justified"),
        ("7/baptism/canon-9", "the remembrance of the baptism"),
        ("13/eucharist/canon-2", "Transubstantiation"),
        ("13/reformation/chapter-1", "the jurisdiction of bishops"),
        ("21/communion/canon-1", "sacrament of the Eucharist; let him"),
        ("25/purgatory", "there is a Purgatory"),
        ("16/bull-of-celebration", "advice and assent of our said venerable brethren"),
    ],
)
def test_trent_passages_are_in_the_right_place(
    trent: dict[str, dict], locator: str, words: str
) -> None:
    assert words in trent[locator]["text"]


def test_trent_has_no_marks_from_the_web_page(trent: dict[str, dict]) -> None:
    for passage in trent.values():
        shown = passage["text"] + (passage["section"]["title"] or "") + passage["label"]
        for mark in ("[Page", "<", ">", "--", "  "):
            assert mark not in shown, passage["id"]


def test_trent_titles_are_corrected(trent: dict[str, dict]) -> None:
    title = trent["13/reformation/chapter-1"]["section"]["title"]
    assert title.endswith("there shall be no appeal.")


def test_trent_reform_chapters_have_a_note(trent: dict[str, dict]) -> None:
    for passage in trent.values():
        if passage["about"] == "reform" and passage["kind"] == "chapter":
            assert passage["notes"], passage["id"]


def test_trent_canons_that_condemn_a_denial_are_the_ones_we_name(
    trent: dict[str, dict],
) -> None:
    denial = r"If any one (denieth|denies|does not confess)"
    found = [i for i, p in trent.items() if p["kind"] == "canon" and re.match(denial, p["text"])]
    assert found == [
        *(f"5/original-sin/canon-{n}" for n in (1, 4, 5)),
        *(f"13/eucharist/canon-{n}" for n in (1, 3, 9)),
        *(f"14/penance/canon-{n}" for n in (4, 6)),
        "21/communion/canon-3",
    ]


def test_trent_canons_say_what_anathema_means_today(trent: dict[str, dict]) -> None:
    for passage in trent.values():
        if passage["kind"] == "canon":
            sources = {note["source"]["title"] for note in passage["notes"]}
            assert {"Unitatis redintegratio", "Code of Canon Law"} <= sources, passage["id"]


def test_trent_canon_out_of_order_is_refused() -> None:
    page = (TRENT / "source/trentall.html").read_text(encoding="utf-8")
    repairs = build.load_repairs(TRENT)
    with pytest.raises(TrentError, match="canon 9 is out of order"):
        parse_trent(page.replace("CANON VIII.", "CANON IX.", 1), repairs)
    with pytest.raises(TrentError, match="repair not found once"):
        parse_trent(page, [{"old": "not in the page", "new": ""}])


@pytest.fixture(scope="module")
def roman() -> dict[str, dict]:
    return {p["id"].removeprefix("roman-catechism/"): p for p in read_passages(ROMAN)}


def test_roman_catechism_is_the_transcription_we_recorded() -> None:
    work = tomllib.loads((ROMAN / "work.toml").read_text(encoding="utf-8"))
    source = (ROMAN / "source/catechism.md").read_bytes()
    assert hashlib.sha256(source).hexdigest() == work["digital_copy"]["sha256"]


def test_roman_catechism_is_complete(roman: dict[str, dict]) -> None:
    assert len(roman) == 1024
    chapters = dict.fromkeys(locator.rsplit("/", 1)[0] for locator in roman)
    assert list(chapters) == [name for _, name in CHAPTERS]
    pages = [p["section"]["pages"] for p in roman.values()]
    assert pages[0][0] == 1
    assert pages[-1][1] == 589
    assert all(first <= last for first, last in pages)
    assert all(a[1] <= b[0] for a, b in pairwise(pages))


def test_roman_catechism_footnotes_are_kept_apart(roman: dict[str, dict]) -> None:
    footnotes = [note for p in roman.values() for note in p["footnotes"]]
    assert len(footnotes) == 2217
    assert all(note["text"] and note["mark"] for note in footnotes)
    for passage in roman.values():
        assert not re.search(r"[{}^#>*_]|\\", passage["text"]), passage["id"]
        first, last = passage["section"]["pages"]
        assert all(first <= note["page"] <= last for note in passage["footnotes"])


@pytest.mark.parametrize(
    ("locator", "words"),
    [
        ("introduction/1", "attained eternal salvation, the principal end of man’s creation"),
        ("creed/article-9/8", "three classes of persons excluded from the Church’s pale"),
        ("sacraments/baptism/23", "even to Jews, infidels and heretics"),
        ("sacraments/eucharist/63", "from the preceding midnight until the moment"),
        ("sacraments/extreme-unction/17", "commonly called, venial sins"),
        ("decalogue/commandment-5/8", "It also forbids suicide."),
        ("prayer/petition-2/10", "In this Petition we ask God that the kingdom of Christ"),
    ],
)
def test_roman_catechism_passages_are_in_the_right_place(
    roman: dict[str, dict], locator: str, words: str
) -> None:
    assert words in roman[locator]["text"]


def test_roman_catechism_only_brackets_are_the_lost_line(roman: dict[str, dict]) -> None:
    found = [i for i, p in roman.items() if re.search(r"[\[\]]", p["text"])]
    assert found == ["creed/article-1/30"]
    lost = re.search(r"\[(.+?)\]", roman[found[0]]["text"])[1]
    bible = {p["id"]: p for p in read_passages(BIBLE)}
    assert lost in bible["douay-rheims/wisdom/11/26"]["text"]


def test_roman_catechism_old_law_in_footnotes_has_a_note(roman: dict[str, dict]) -> None:
    for passage in roman.values():
        if any("Code" in note["text"] for note in passage["footnotes"]):
            assert any("Code of 1917" in note["text"] for note in passage["notes"])


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("{2}", "{3}", "page"),
        ("# Part II: The Sacraments", "# Something else", "chapter"),
        ("[^1-1]:", "[^1-99]:", "footnote"),
    ],
)
def test_roman_catechism_damage_is_refused(old: str, new: str, message: str) -> None:
    source = (ROMAN / "source/catechism.md").read_text(encoding="utf-8")
    assert old in source
    with pytest.raises(RomanCatechismError, match=message):
        parse_roman_catechism(source.replace(old, new, 1))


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
