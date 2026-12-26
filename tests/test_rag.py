import json
import tomllib
from pathlib import Path

import numpy as np
import pytest
from build_index import PIECE_WORDS, build, load_passages, pieces, verse_groups
from search import Library, article_of

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = tomllib.loads((ROOT / "rag" / "questions.toml").read_text("utf-8"))["question"]
WORRY = "douay-rheims/matthew/6/34"


def fake_embed(texts):
    """Stands in for the model: it only knows that worrying and being solicitous match."""
    return [
        [1.0, 0.0] if "solicitous" in text or "worry" in text else [0.0, 1.0]
        for _, text in texts
    ]


@pytest.fixture(scope="module")
def passages():
    return load_passages()


@pytest.fixture(scope="module")
def library(passages, tmp_path_factory):
    index = tmp_path_factory.mktemp("rag") / "library.db"
    build(passages, index, "fake", fake_embed)
    embed = lambda question: fake_embed([("", question)])[0]  # noqa: E731
    judge = lambda _, texts: [float("steal" in text) - 3 for text in texts]  # noqa: E731
    return Library(index, embed, judge)


def ids(results):
    return [result["passage"]["id"] for result in results]


def test_every_passage_is_in_the_index(passages, library):
    assert library.ids == [passage["id"] for passage in passages]
    assert set(library.owners) == set(range(len(passages)))


def test_test_questions_point_at_real_passages(library):
    assert len(QUESTIONS) == 100
    for question in QUESTIONS:
        missing = [i for i in question["find"] if i not in library.numbers]
        assert not missing, f"{question['text']}: {missing}"


def test_meaning_finds_what_keywords_miss(library):
    question = "worry"
    assert WORRY not in ids(library.search(question, limit=100, mode="keyword"))
    result = library.search(question, 1, "meaning")[0]
    texts = [passage["text"] for passage in [result["passage"], *result["related"]]]
    assert any("solicitous" in text for text in texts)


def test_an_objection_is_never_the_result_itself(library):
    objections = [i for i in library.ids if "/objection-" in i and i.count("/") == 4]
    for passage_id in objections:
        ids = library.result(passage_id)["ids"]
        answer = passage_id.rsplit("/", 1)[0] + "/answer"
        assert passage_id in ids
        assert ids[0] == answer or answer not in library.numbers


def test_each_article_is_shown_once_and_no_work_is_crowded_out(library):
    results = library.search("Is it lawful to steal?", 10, "both")
    articles = [article_of(i) for i in ids(results) if i.startswith("summa/")]
    assert len(articles) == len(set(articles))
    works = [i.split("/")[0] for i in ids(results)]
    assert min(works.count(work) for work in ("baltimore-2", "douay-rheims", "summa")) >= 1


def test_judged_results_say_whether_they_are_likely(library):
    results = library.search("Is it lawful to steal?", 10, "judged")
    assert "steal" in library.text_to_judge([results[0]["passage"]["id"]])
    assert [r["fit"] for r in results] == sorted((r["fit"] for r in results), reverse=True)
    assert {r["likely"] for r in results if r["fit"] == -3} <= {False}


def test_a_verse_comes_with_its_neighbors(library):
    assert library.related("douay-rheims/matthew/6/34") == [
        "douay-rheims/matthew/6/32",
        "douay-rheims/matthew/6/33",
    ]


def test_notes_on_a_passage_come_with_it(library):
    result = library.search("Baltimore Catechism q. 257", 1, "keyword")[0]
    assert result["passage"]["id"] == "baltimore-2/257"
    assert result["passage"]["notes"]


def test_a_question_in_both_catechisms_is_shown_once(library):
    results = ids(library.search("What is the fast necessary for Holy Communion?", 20, "keyword"))
    assert "baltimore-2/257" in results
    assert "baltimore-3/905" not in results
    results = ids(library.search("Baltimore Catechism No. 3, q. 905, on the fast", 20, "keyword"))
    assert results[0] == "baltimore-3/905"
    assert "baltimore-2/257" not in results


def test_a_repeated_question_that_says_more_is_shown_too(library):
    results = ids(library.search("Are all Fridays days of abstinence?", 20, "keyword"))
    assert "baltimore-3/1344" in results
    copies = [i for i in library.ids if "also_in" in library.passage(i)]
    assert set(copies) - set(library.copies) == {"baltimore-3/1344"}


def test_what_only_the_longer_catechism_has_is_found(library):
    results = ids(library.search("How many mysteries of the Rosary are there?", 10, "both"))
    assert "baltimore-3/1083" in results


@pytest.mark.parametrize(
    ("question", "first"),
    [
        ("What does John 6:54 mean?", "douay-rheims/john/6/54"),
        ("Psalm 23:4", "douay-rheims/psalms/22/4"),
        ("1 Samuel 3:10", "douay-rheims/1-kings/3/10"),
        ("2 Chronicles 7:14", "douay-rheims/2-paralipomenon/7/14"),
        ("Baltimore Catechism, question 1083", "baltimore-3/1083"),
        ("Baltimore Catechism, question 257", "baltimore-2/257"),
        ("ST I, q. 2, a. 3", "summa/1/2/3/answer"),
        ("ST II-II, q. 66, a. 7", "summa/2-2/66/7/answer"),
        ("Council of Trent, Session 6, canon 9", "trent/6/justification/canon-9"),
        ("Trent, sess. XIII, chapter IV", "trent/13/eucharist/chapter-4"),
        ("Council of Trent, session 7, canon 5 on baptism", "trent/7/baptism/canon-5"),
        ("Session 24, canon 3 of the Council of Trent", "trent/24/matrimony/canon-3"),
        ("Trent, 13th session, canon 2", "trent/13/eucharist/canon-2"),
    ],
)
def test_citations_come_first(library, question, first):
    result = library.search(question, 1, "keyword")[0]
    assert (result["passage"]["id"], result["match"]) == (first, "citation")


def test_the_councils_teaching_comes_before_its_own_business(library):
    question = "What did the Council of Trent teach about the Real Presence in the Eucharist?"
    results = library.search(question, 10, "keyword")
    about = [r["passage"].get("about") for r in results]
    assert "doctrine" in about
    assert "procedure" not in about[: about.index("doctrine")]


def test_the_councils_catechism_is_found_by_its_chapter_and_headings(library):
    question = "What does the Roman Catechism say about the necessity of baptism?"
    ids = [r["passage"]["id"] for r in library.search(question, 5, "keyword")]
    assert any(i.startswith("roman-catechism/sacraments/baptism/") for i in ids)


def test_odd_questions_do_not_break_the_search(library):
    for question in ["", "?!", 'a "quoted" AND (odd) OR* NEAR question', "John 999:999", "the"]:
        assert isinstance(library.search(question, 3, "keyword"), list)


def test_long_texts_are_split_without_losing_words(passages):
    for passage in passages:
        if passage["id"].startswith("summa/") and len(passage["text"].split()) > PIECE_WORDS:
            assert " ".join(pieces(passage["text"])).split() == passage["text"].split()


def test_every_verse_is_in_a_group(passages, library):
    covered = set()
    for number, _ in verse_groups(passages):
        middle = passages[number]["id"]
        covered.update([middle, *library.related(middle)])
    assert covered == {p["id"] for p in passages if p.get("kind") == "verse"}


def test_results_can_be_sent_as_json(library):
    assert json.dumps(library.search("worry", 2))


def test_numbers_keep_their_values(library):
    assert np.allclose(np.linalg.norm(library.vectors, axis=1), 1)


def test_the_second_model_is_only_used_when_asked(library, monkeypatch):
    def refuse(*_):
        raise AssertionError("judged")

    monkeypatch.setattr(library, "judge", refuse)
    assert {r["fit"] for r in library.search("Is it lawful to steal?")} == {None}
