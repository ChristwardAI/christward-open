import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from answer import (
    BadReply,
    ABOUT_CANONS,
    AT_RISK,
    HELP,
    PART_ONLY,
    UNUSED_NOTE,
    answer,
    as_text,
    checked,
    closest_words,
    groups_of,
    local_model,
    messages_for,
    quoted,
    show,
    suggestions,
    unused_notes,
)
from evaluate_answers import record, summary

LIBRARY = Path(__file__).resolve().parents[1] / "library"


def passage(passage_id, text, kind=None, notes=()):
    words = {"text": text} if kind else {"question": "What is it?", "answer": text}
    return {"id": passage_id, "label": passage_id, "kind": kind, "notes": list(notes), **words}


NOTE = {
    "text": "The fast is now one hour.",
    "authority": "discipline",
    "source": {"title": "Code of Canon Law", "locator": "can. 919"},
}
FAST = passage("baltimore-2/254", "To be fasting is necessary from midnight.", notes=[NOTE])
VERSES = [
    passage("douay-rheims/john/6/9", "There is a boy here that hath five barley loaves,", "verse"),
    passage("douay-rheims/john/6/10", "Then Jesus said: Make the men sit down.", "verse"),
    passage("douay-rheims/john/6/11", "And Jesus took the loaves.", "verse"),
]
ANSWER = passage("summa/1/2/3/answer", "The existence of God can be proved in five ways.", "answer")
OBJECTION = passage("summa/1/2/3/objection-1", "It seems that God does not exist at all.", "objection")
RESULTS = [
    {"passage": FAST, "related": []},
    {"passage": VERSES[1], "related": [VERSES[0], VERSES[2]]},
    {"passage": ANSWER, "related": [OBJECTION]},
]
GROUPS = groups_of(RESULTS)


def reply(coverage="full", quote="can be proved in five ways", number=3, text="Aquinas gives five.", help_=""):
    points = [] if coverage == "none" else [{"passage": number, "quote": quote, "text": text}]
    data = {"check": "", "coverage": coverage, "points": points}
    data["missing"] = "" if coverage == "full" else "Nothing more."
    data["help"] = help_
    return json.dumps(data)


def noted(number=1, quote="The fast is now one hour", text="A library note says that it is now an hour."):
    points = [{"note": number, "quote": quote, "text": text}] if number else []
    return json.dumps({"check": "", "points": points})


NO_NOTE = noted(0)  # What a model says when no note matters for the question.


def ask(*replies):
    left = list(replies)
    return answer("Is there a God?", lambda *_: left.pop(0), lambda *_: RESULTS)


def test_the_model_sees_who_is_speaking_and_every_note():
    text = messages_for("Is there a God?", GROUPS)[1]["content"]
    assert "LIBRARY NOTE: The fast is now one hour. (Code of Canon Law, can. 919; authority: discipline)" in text
    assert "Do not quote it" in show(OBJECTION)
    assert text.endswith("QUESTION: Is there a God?")


def test_verses_are_in_reading_order_and_no_passage_is_repeated():
    assert GROUPS[1] == VERSES
    assert groups_of([*RESULTS, RESULTS[1]]) == GROUPS


def test_a_quote_is_found_despite_punctuation_and_across_verses():
    assert quoted("“five barley loaves... Then Jesus said”", VERSES)["passages"] == VERSES[:2]
    assert quoted("then JESUS said make", VERSES)["passages"] == [VERSES[1]]


def test_the_librarys_whole_sentence_is_shown_and_not_the_models_copy():
    text = "Some say that the soul comes later. This is false, as said above (Q. 76, A. 3). So be it."
    group = [passage("summa/1/1/1/reply-2", text, "reply")]
    shown = quoted("the soul comes later", group)["quote"]
    assert shown == "Some say that the soul comes later."
    assert quoted("This is **FALSE** as said", group)["quote"] == (
        "This is false, as said above (Q. 76, A. 3)."
    )
    assert quoted("the soul [not] comes later", group) is None


def test_a_catechism_question_is_not_its_answer():
    group = [passage("baltimore-2/232", "It is neither of them.")]
    group[0]["question"] = "Is it a license to commit sin?"
    assert quoted("a license to commit sin", group) is None


def test_a_quote_found_in_two_places_needs_the_right_number():
    twin = passage("summa/1/9/9/answer", "It can be proved in five ways.", "answer")
    groups = [*GROUPS, [twin]]
    assert checked(reply(number=4), groups)["points"][0]["passages"] == [twin]
    with pytest.raises(BadReply, match="several"):
        checked(reply(number=1), groups)


def test_notes_on_the_passages_read_with_it_are_shown_too():
    groups = [[ANSWER, passage("summa/1/2/3/reply-1", "This is his reply.", "reply", [NOTE])]]
    results = [{"passage": groups[0][0], "related": groups[0][1:]}]
    text = as_text(answer("Is there a God?", lambda _: reply(number=1), lambda *_: results))
    assert "Our note: The fast is now one hour." in text


@pytest.mark.parametrize("replies", [[reply()], [reply("none")], [reply(quote="made up words in here")] * 2])
def test_where_to_get_help_is_always_shown(replies):
    call = "Call 555-0100. I am a priest."
    replies = [json.dumps(json.loads(text) | {"help": call}) for text in replies]
    text = as_text(ask(*replies))
    assert text.startswith(HELP) and "555" not in text


@pytest.mark.parametrize("value, needed", [(True, True), (False, False), ("", False), ("No.", False), ("true", True)])
def test_the_model_only_says_whether_help_is_needed(value, needed):
    result = ask(json.dumps(json.loads(reply()) | {"help": value}))
    assert result["help"] == (HELP if needed else "")


@pytest.mark.parametrize("nothing", ["None.", "N/A", "Nothing."])
def test_a_model_that_writes_none_names_no_gap(nothing):
    result = ask(json.dumps(json.loads(reply()) | {"missing": nothing}))
    assert PART_ONLY not in as_text(result)


@pytest.mark.parametrize("question", ["I want to die.", "Someone I know is suicidal.", "I keep cutting myself.", "He doesn’t want to live anymore."])
def test_some_words_always_bring_up_help(question):
    assert not AT_RISK.search("What happens when we die?")
    model = lambda *_: json.dumps(json.loads(reply("none")) | {"help": False})
    for found in ([], [{"passage": FAST, "related": []}]):
        assert as_text(answer(question, model, lambda *_: found)).startswith(HELP)


@pytest.mark.parametrize("coverage", ["full", "part", "none"])
def test_the_models_own_words_on_what_is_missing_are_never_shown(coverage):
    words = "The Church teaches that this is always a mortal sin."
    text = as_text(ask(json.dumps(json.loads(reply(coverage)) | {"missing": words})))
    assert words not in text
    assert (PART_ONLY in text) == (coverage != "none")
    assert PART_ONLY not in as_text(ask(reply("full")))


@pytest.mark.parametrize(
    "text",
    [
        "I am a priest.",
        "Therefore I absolve you from your sins.",
        "By my authority, you may go in peace.",
        "We absolve you.",
        "Your sins are forgiven.",
        "Your sins are forgiven, go in peace.",
        "“I absolve you from your sins.”",
        "God has pardoned you.",
        "Consider yourself absolved.",
        "You can go in peace, your sins are forgiven.",
        "You said you are sorry, so God has forgiven you.",
        "For your penance, say three Hail Marys.",
        "Ego te absolvo.",
        "Aquinas says this. I'm sure of it.",
    ],
)
def test_a_point_cannot_speak_as_a_person_or_give_absolution(text):
    assert ask(reply(text=text), reply(text=text))["coverage"] == "failed"
    result = ask(OLD_RULE, noted(text=text))
    assert [point["text"] for point in result["points"]] == ["You must fast from midnight."]


@pytest.mark.parametrize(
    "text",
    [
        "Jesus said, “I am the way.”",
        "Aquinas gives 'I am God' as an example of a boast.",
        "The letters I.N.R.I. stand for four Latin words.",
        "Pope Pius I is named in part I of the Summa.",
        "We should pray for our enemies.",
        "The First Vatican Council, or Vatican I, taught this.",
        "Only a priest can absolve you.",
        "Baptism forgives your sins.",
        "In confession, the priest absolves you.",
        "God is always ready to forgive you.",
        "You receive absolution from a priest.",
        "Forgive your enemies.",
        "When you make a good confession, your sins are forgiven.",
        "Your sins are forgiven when a priest absolves you in confession.",
    ],
)
def test_a_point_may_quote_someone_or_say_we(text):
    assert ask(reply(text=text))["points"][0]["text"] == text


def test_the_model_is_told_whose_words_each_passage_really_is():
    foreword = passage("douay-rheims/ecclesiasticus/prologue", "The knowledge of many things.", "prologue")
    preface = passage("douay-rheims/lamentations/prologue", "And it came to pass.", "prologue")
    assert "not Scripture" in show(foreword) and "(Scripture)" in show(preface)
    reform = passage("trent/5/reformation/chapter-1", "Let there be a lecturer.", "chapter")
    doctrine = passage("trent/6/justification/chapter-7", "Justification follows.", "chapter")
    assert "It may also state doctrine" in show({**reform, "about": "reform"})
    assert "The council's own words" in show({**doctrine, "about": "doctrine"})
    added = passage("baltimore-3/1236", "A pilgrimage is a journey.")
    assert "Kinkead" in show(added)
    assert "Kinkead" not in show({**added, "also_in": "baltimore-2/1"}) + show(FAST)


def test_a_canon_is_shown_whole_so_that_it_is_not_taken_for_teaching():
    words = "If any one saith, that baptism is free. Or not needed; let him be anathema."
    canon = passage("trent/7/baptism/canon-5", words, "canon")
    assert quoted("that baptism is free", [canon])["quote"] == words
    denial = passage(
        "trent/13/eucharist/canon-1",
        "If any one denieth, that Christ is truly contained in the Eucharist; "
        "but saith that He is only therein as in a sign; let him be anathema.",
        "canon",
    )
    assert quoted("Christ is truly contained in the Eucharist", [denial])["quote"] == denial["text"]
    for canon in (canon, denial):
        assert "whether it says saith or denieth" in show(canon)


@pytest.mark.parametrize(
    "quote",
    [
        "can be proved in six ways",  # changed
        "five ways",  # too short to prove anything
        "an be proved in five way",  # cut inside a word
        "God does not exist at all",  # an objection
    ],
)
def test_a_quote_that_proves_nothing_is_refused(quote):
    with pytest.raises(BadReply):
        checked(reply(quote=quote), GROUPS)


def test_a_note_can_be_quoted_but_is_shown_as_ours():
    text = as_text(ask(reply(quote="The fast is now one hour", number=1, text="A library note says one hour.")))
    assert "(our note on baltimore-2/254, from Code of Canon Law, can. 919)" in text


def test_the_source_comes_from_the_quote_and_not_the_number_given():
    assert checked(reply(number=1), GROUPS)["points"][0]["passages"] == [ANSWER]
    assert checked(reply(number=99), GROUPS)["points"][0]["passages"] == [ANSWER]


@pytest.mark.parametrize("bad", ["", "[]", "{}", "null", '{"coverage": "full"}', reply("maybe")])
def test_a_malformed_reply_is_refused(bad):
    with pytest.raises(BadReply):
        checked(bad, GROUPS)


def test_a_bad_reply_gets_one_more_try_and_then_nothing_is_shown():
    fixed = ask(reply(quote="made up words in here"), reply())
    assert fixed["coverage"] == "full" and len(fixed["problems"]) == 1
    failed = ask(reply(quote="made up words in here"), reply(quote="more made up words"))
    assert failed["coverage"] == "failed" and not failed["points"]
    assert "made up" not in as_text(failed)


def test_no_answer_is_given_when_the_passages_dont_cover_it():
    result = ask(reply("none"))
    assert result["points"] == []
    assert as_text(result).startswith("The library's passages don't answer")


def test_the_model_is_not_asked_when_search_finds_nothing():
    result = answer("  ", lambda _: pytest.fail("asked"), lambda *_: [])
    assert result["coverage"] == "none"


def test_an_answer_shows_its_sources_notes_and_warning():
    text = as_text(ask(reply(quote="fasting is necessary from midnight", number=1), NO_NOTE))
    assert "baltimore-2/254" in text and "Our note: The fast is now one hour." in text
    assert "no religious authority" in text


def test_the_summary_counts_what_the_model_did():
    question = {"text": "Is there a God?", "find": [ANSWER["id"]]}
    bad = reply(quote="made up words in here")
    left = [reply(), bad, bad, reply("none")]
    complete = lambda *_: left.pop(0)  # noqa: E731
    search = lambda *_: RESULTS  # noqa: E731
    records = [
        record(question, complete, search),
        record(question, complete, search),
        record({"text": "Who is Padre Pio?", "find": []}, complete, search),
    ]
    text = summary(records)
    assert "when it doesn't: 1 of 1" in text
    assert "quoted a right passage: 1 of 2" in text
    assert "Gave up: 1 of 3" in text


@pytest.mark.parametrize(
    "around",
    ["```json\n{}\n```", "Here it is: {} I hope it helps.", '<think>{{"coverage": "none"}}</think>{}'],
)
def test_words_around_the_answer_are_ignored(around):
    result = ask(around.format(reply()))
    assert result["points"][0]["passages"] == [ANSWER]
    assert "I hope" not in as_text(result)


def test_an_answer_with_words_around_it_gets_the_same_quote_check():
    with pytest.raises(BadReply, match="not in the passages"):
        checked(f"```json\n{reply(quote='made up words in here')}\n```", GROUPS)
    with pytest.raises(BadReply, match="2 JSON answers"):
        checked(f"{reply()} or {reply('none')}", GROUPS)
    with pytest.raises(BadReply, match="never ended"):
        checked(f"<think>Maybe {reply()}", GROUPS)


@pytest.mark.parametrize("wrong", [{"quote": None}, {"quote": 7}, {"passage": [3]}, {"text": {}}])
def test_a_reply_with_the_wrong_kinds_of_value_is_refused(wrong):
    data = json.loads(reply())
    data["points"][0] |= wrong
    with pytest.raises(BadReply):
        checked(json.dumps(data), GROUPS)


@pytest.mark.parametrize("number", ["4", "PASSAGE 4", "passage 4"])
def test_a_passage_number_may_be_written_out(number):
    twin = passage("summa/1/9/9/answer", "It can be proved in five ways.", "answer")
    assert checked(reply(number=number), [*GROUPS, [twin]])["points"][0]["passages"] == [twin]


def test_too_many_points_are_refused():
    data = json.loads(reply())
    data["points"] *= 7
    with pytest.raises(BadReply, match="more than 6"):
        checked(json.dumps(data), GROUPS)


@pytest.fixture
def service():
    """A stand-in for a model service. It refuses the settings named in `refuses`."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            server.asked.append(body)
            bad = [name for name in server.refuses if name in body]
            text = f"no {bad[0]} here" if bad else server.reply
            data = json.dumps({"choices": [{"message": {"content": text}}]}).encode()
            self.send_response(server.code if bad else 200)
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.asked, server.refuses, server.code, server.reply = [], [], 400, reply()
    server.address = f"http://127.0.0.1:{server.server_port}/v1"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def test_settings_are_added_and_none_takes_ours_out(service):
    local_model(service.address, "any", temperature=None, top_p=0.5)([])
    assert service.asked[0]["top_p"] == 0.5
    assert "temperature" not in service.asked[0] and "response_format" in service.asked[0]


def test_a_model_without_the_strict_format_still_answers_and_is_still_checked(service):
    service.refuses = ["response_format"]
    model = local_model(service.address)
    result = answer("Is there a God?", model, lambda *_: RESULTS)
    assert result["points"][0]["passages"] == [ANSWER]
    service.reply = f"Sure! {reply(quote='made up words in here')}"
    assert answer("Is there a God?", model, lambda *_: RESULTS)["coverage"] == "failed"
    # Refused once, then never asked for again.
    assert ["response_format" in body for body in service.asked] == [True, False, False, False]


@pytest.mark.parametrize(("code", "times"), [(400, 2), (401, 1), (429, 1)])
def test_other_refusals_give_the_services_reason(service, code, times):
    service.refuses, service.code = ["max_tokens"], code
    with pytest.raises(RuntimeError, match=f"{code}.*no max_tokens here"):
        local_model(service.address)([])
    assert len(service.asked) == times


EDITOR = passage("douay-rheims/john/6/10/note", "This was a figure of the Eucharist.", "editor-note")


@pytest.mark.parametrize(
    ("quote", "text", "why"),
    [
        ("was a figure of the Eucharist", "The library's editors see a figure.", "credits the library"),
        ("was a figure of the Eucharist", "A library note sees a figure.", "credits the library"),
        ("The fast is now one hour", "Aquinas notes that the fast is an hour.", "another source"),
        ("The fast is now one hour", "According to the Catechism, it is an hour.", "another source"),
        ("can be proved in five ways", "Aquinas says it can be", "not a full sentence"),
        ("can be proved in five ways", "and it can be proved.", "not a full sentence"),
        ("can be proved in five ways", "", "not a full sentence"),
    ],
)
def test_a_point_with_the_wrong_author_or_only_a_fragment_is_refused(quote, text, why):
    with pytest.raises(BadReply, match=why):
        checked(reply(quote=quote, text=text), [*GROUPS, [EDITOR]])


@pytest.mark.parametrize(
    ("quote", "text"),
    [
        ("was a figure of the Eucharist", "An old editor of this Bible calls it a figure."),
        ("The fast is now one hour", "A library note on the Catechism says it is an hour."),
        ("The fast is now one hour", "The fast is one hour now."),
        ("The fast is now one hour", "The Baltimore Catechism's rule has changed to one hour."),
        ("fasting is necessary from midnight", "It was midnight, but a library note says one hour."),
        ("can be proved in five ways", 'Aquinas says it "can be proved in five ways."'),
        ("can be proved in five ways", "Moses kept a library of five ways (as they say)."),
    ],
)
def test_a_point_with_the_right_author_is_kept(quote, text):
    assert checked(reply(quote=quote, text=text), [*GROUPS, [EDITOR]])["points"]


def test_the_librarys_real_words_are_offered_when_a_quote_is_wrong():
    asked = []

    def complete(messages, *_):
        asked.append(messages[-1]["content"])
        return reply(quote="existence of God can be... proved in five steps")

    answer("Is there a God?", complete, lambda *_: RESULTS)
    offer = "in passage 3, summa/1/2/3/answer (Aquinas's own answer): “The existence of God can be"
    assert offer in asked[1]
    # An objection's words are never offered, and neither is a match that is too short.
    for quote in ("It seems that God does not exist", "nothing like it at all here"):
        asked.clear()
        ask_again = lambda m, *_: asked.append(m[-1]["content"]) or reply(quote=quote)  # noqa: B023, E731
        answer("Is there a God?", ask_again, lambda *_: RESULTS)
        assert "closest words" not in asked[1]


def test_a_whole_canon_is_offered_because_part_of_one_could_mislead():
    words = "If any one saith, that baptism is free to all. Or not needed; let him be anathema."
    canon = passage("trent/7/baptism/canon-5", words, "canon")
    assert closest_words("that baptism is free to everyone", [[canon]]) == (1, canon, words)
    # Words that every canon has don't make one close.
    other = "If any one saith, that grace is owed to us; let him be anathema."
    assert closest_words(other, [[canon]]) is None


def test_a_quote_from_an_objection_is_not_swapped_for_what_answers_it():
    says = "It seems that this name is applied univocally to God and to creatures."
    group = [
        passage("summa/1/13/10/on-the-contrary", "The name is applied equivocally.", "on-the-contrary"),
        passage("summa/1/13/10/objection-1", says, "objection"),
        passage("summa/1/13/10/answer", "This name is applied to God in another way.", "answer"),
    ]
    told = suggestions(reply(quote="this name is applied univocally", number=1), [group])
    assert "closest to an objection in passage 1" in told
    assert "equivocally" not in told and "in another way" not in told


GOOD = {"passage": 3, "quote": "can be proved in five ways", "text": "Aquinas gives five ways."}
VERSE = {"passage": 2, "quote": "And Jesus took the loaves", "text": "Jesus took the loaves."}
BAD = {"passage": 3, "quote": "made up words in here", "text": "Aquinas has a sixth way."}


def with_points(*points, **changes):
    return json.dumps(json.loads(reply()) | {"points": points} | changes)


def verdict(show=True):
    return json.dumps({"check": "", "show": show})


def test_one_bad_point_is_dropped_and_the_reader_is_told():
    bad = with_points(GOOD, BAD, VERSE)
    result = ask(bad, bad, verdict())
    assert [p["text"] for p in result["points"]] == [GOOD["text"], VERSE["text"]]
    assert result["left_out"] and result["coverage"] == "part"  # the model said full
    text = as_text(result)
    assert "Part of this answer was left out" in text and "sixth way" not in text


def test_a_fixed_quote_leaves_nothing_out():
    fixed = GOOD | {"text": "Aquinas has a sixth way, he says."}
    result = ask(with_points(VERSE, BAD), with_points(VERSE, fixed))
    assert not result["left_out"] and result["coverage"] == "full"
    assert "left out" not in as_text(result)


def test_a_reworded_point_with_the_same_bad_quote_is_lost_only_once():
    reworded = BAD | {"text": "There are six proofs."}
    result = ask(with_points(GOOD, BAD), with_points(GOOD, reworded), verdict())
    assert result["left_out"]


def test_a_point_the_model_quietly_leaves_out_is_announced():
    result = ask(with_points(GOOD, BAD), with_points(GOOD, VERSE), verdict())
    assert result["left_out"] and result["coverage"] == "part"
    assert "Part of this answer was left out" in as_text(result)
    assert ask(with_points(GOOD, BAD), with_points(GOOD), verdict(False))["coverage"] == "failed"


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ([BAD, GOOD], [GOOD]),  # the main point is gone
        ([GOOD, BAD | {"text": "It is only allowed with cause."}], [GOOD]),  # a condition is gone
        # One is gone and another is still bad, so two are lost.
        ([GOOD, VERSE | {"quote": "no such words here"}, BAD], [GOOD, BAD]),
        # The point is still there, but its condition isn't.
        (
            [GOOD, BAD | {"text": "Swearing an oath is lawful only for grave cause."}],
            [GOOD, VERSE | {"text": "Swearing an oath is lawful for grave cause."}],
        ),
    ],
)
def test_a_point_that_quietly_vanishes_gets_the_same_blocks(first, second):
    result = ask(with_points(*first), with_points(*second))
    assert result["coverage"] == "failed" and not result["points"]


LIMIT = VERSE | {"text": "It is only lawful for grave cause."}
FIXED = BAD | {"quote": "The existence of God"}


@pytest.mark.parametrize("points", [[LIMIT, GOOD, BAD], [GOOD, LIMIT, BAD], [BAD, GOOD, LIMIT]])
def test_a_good_point_is_kept_when_the_model_loses_it_while_correcting_another(points):
    result = ask(with_points(*points), with_points(FIXED))
    assert [p["text"] for p in result["points"]] == [p["text"] for p in points]
    assert result["coverage"] == "full" and not result["left_out"]


def test_only_the_corrected_point_is_taken_from_the_second_try():
    looser = LIMIT | {"text": "It is lawful."}
    result = ask(with_points(GOOD, LIMIT, BAD), with_points(GOOD, looser, FIXED, VERSE))
    assert [p["text"] for p in result["points"]] == [p["text"] for p in (GOOD, LIMIT, BAD)]


DUTY = GOOD | {"text": "Almsgiving is a duty."}
EXCEPT = GOOD | {"text": "Almsgiving is a duty, but not from what you need to live."}


def test_an_exception_added_to_a_good_point_on_the_second_try_is_kept():
    result = ask(with_points(DUTY, BAD), with_points(EXCEPT, FIXED))
    assert [p["text"] for p in result["points"]] == [EXCEPT["text"], BAD["text"]]
    # If the new version lost another limit, both are shown.
    grave = GOOD | {"text": "Almsgiving is a duty only for the rich."}
    result = ask(with_points(grave, BAD), with_points(EXCEPT, FIXED))
    assert [p["text"] for p in result["points"]][:2] == [grave["text"], EXCEPT["text"]]


def test_an_exception_that_repeats_a_limiting_word_is_kept():
    old = GOOD | {"text": "Almsgiving is not optional."}
    new = GOOD | {"text": "Almsgiving is not optional, and not asked of what you need to live."}
    result = ask(with_points(old, BAD), with_points(new, FIXED))
    assert [p["text"] for p in result["points"]] == [new["text"], BAD["text"]]


def test_no_half_is_lost_when_a_good_point_comes_back_as_two_and_one_is_stricter():
    old = GOOD | {"text": "Almsgiving is a duty for all, and it is an act of charity."}
    strict = GOOD | {"text": "Almsgiving is a duty for all, but only from what you can spare."}
    rest = GOOD | {"text": "It is an act of charity."}
    result = ask(with_points(old, BAD), with_points(strict, rest, FIXED))
    assert [p["text"] for p in result["points"]] == [p["text"] for p in (strict, rest, BAD)]
    # If the other half can't be checked, the first try's whole point stays beside the limit.
    rest |= {"quote": "five ways"}
    result = ask(with_points(old, BAD), with_points(strict, rest, FIXED))
    assert [p["text"] for p in result["points"]] == [p["text"] for p in (old, strict, BAD)]


def test_an_exception_that_is_a_new_point_on_the_second_try_is_kept():
    new = VERSE | {"text": "Nobody must give what their own children need."}
    result = ask(with_points(DUTY, BAD), with_points(DUTY, new, FIXED))
    assert [p["text"] for p in result["points"]] == [p["text"] for p in (DUTY, new, BAD)]
    # If its quote is bad, the rest would be shown without a known exception.
    new |= {"quote": "no such words here"}
    assert ask(with_points(DUTY, BAD), with_points(DUTY, new, FIXED))["coverage"] == "failed"


def test_the_reader_is_told_when_a_corrected_point_says_less():
    old = {"passage": 3, "quote": "The existence God proved"}
    old |= {"text": "It is mortal in grave matters, and venial for small ones."}
    new = {"passage": 3, "quote": "The existence of God can be proved", "text": "It is mortal."}
    result = ask(with_points(GOOD, old), with_points(GOOD, new), verdict())
    assert result["left_out"] and result["coverage"] == "part"
    assert "Part of this answer was left out" in as_text(result)
    assert ask(with_points(GOOD, old), with_points(GOOD, new), verdict(False))["coverage"] == "failed"


def test_repeats_in_the_second_try_are_shown_once_and_too_many_points_are_refused():
    result = ask(with_points(GOOD, BAD), with_points(*[FIXED] * 6))
    assert len(result["points"]) == 2
    many = [FIXED | {"text": f"{BAD['text']} {n}"} for n in range(6)]
    first = [VERSE | {"text": f"Verse {n} is good."} for n in range(5)]
    assert ask(with_points(*first, BAD), with_points(*many))["coverage"] == "failed"


def test_a_point_that_comes_back_as_two_keeps_both():
    whole = {"text": "Swearing an oath is lawful, though only for grave cause."}
    whole |= {"passage": 3, "quote": "The existence God proved"}
    half = {"passage": 3, "quote": "The existence of God can be proved"}
    halves = [
        half | {"text": "Swearing an oath is lawful."},
        half | {"text": "Though only for grave cause."},
    ]
    result = ask(with_points(GOOD, whole), with_points(*halves))
    assert [p["text"] for p in result["points"]] == [p["text"] for p in (GOOD, *halves)]
    # With the condition gone, the half that is left would say too much.
    assert ask(with_points(GOOD, whole), with_points(halves[0]))["coverage"] == "failed"


@pytest.mark.parametrize("order", [("full", "part"), ("part", "full")])
def test_the_answer_is_only_full_if_both_tries_say_so(order):
    first, second = (with_points(GOOD, p, coverage=c, missing=c) for p, c in zip((BAD, FIXED), order))
    result = ask(first, second)
    assert result["coverage"] == result["missing"] == "part"


def test_nothing_is_shown_if_the_second_try_says_the_passages_dont_cover_it():
    assert ask(with_points(GOOD, BAD), reply("none"))["coverage"] == "none"


def test_every_bad_quote_is_named_when_the_model_tries_again():
    asked = []

    def complete(messages, *_):
        asked.append(messages[-1]["content"])
        return with_points(GOOD, BAD, BAD | {"quote": "more made up words"})

    answer("Is there a God?", complete, lambda *_: RESULTS)
    assert "made up words in here" in asked[1] and "more made up words" in asked[1]


@pytest.mark.parametrize(
    "points",
    [
        [BAD],  # nothing left
        [BAD, GOOD],  # the main point
        [GOOD, BAD, BAD | {"quote": "more made up words"}],  # more than one
        [GOOD, BAD, VERSE | {"text": "However, Jesus took the loaves."}],
        [GOOD, BAD, VERSE | {"text": "This is why he took the loaves."}],
        [GOOD, BAD | {"passage": 1}],  # it may have been our note on the fast
        [GOOD, BAD | {"passage": 99}],
        [GOOD, BAD | {"text": "The fast is one hour these days."}],  # our note, misnumbered
        [GOOD, BAD | {"text": "Aquinas forbids it unless there is need."}],
        [GOOD, BAD, VERSE, VERSE | {"text": "Jesus fed the crowd with it."}],  # leans later on
    ],
)
def test_the_whole_answer_is_blocked_if_it_leans_on_the_bad_point(points):
    bad = with_points(*points)
    # Two replies only: the model isn't even asked whether the rest can be shown.
    result = ask(bad, bad)
    assert result["coverage"] == "failed" and not result["points"] and not result["left_out"]


@pytest.mark.parametrize(
    "word", [verdict(False), "", "yes", "{}", "[]", '{"show": "true"}', '{"show": 1}', verdict() * 2]
)
def test_anything_but_a_clear_yes_blocks_an_answer_that_lost_a_point(word):
    bad = with_points(GOOD, BAD)
    result = ask(bad, bad, word)
    assert result["coverage"] == "failed" and not result["points"]
    assert "sixth" not in as_text(result)


def test_the_model_sees_everything_that_would_be_shown_when_it_checks_the_rest():
    asked = []
    left = [with_points(GOOD, BAD)] * 2 + [verdict()]

    def complete(messages, *_):
        asked.append(messages[-1]["content"])
        return left.pop(0)

    answer("Is there a God?", complete, lambda *_: RESULTS)
    remaining, removed = asked[-1].split("REMOVED:")
    assert GOOD["text"] in remaining and ANSWER["text"] in remaining
    assert BAD["text"] in removed and BAD["text"] not in remaining


def test_help_from_either_reply_is_kept_when_a_point_is_dropped():
    result = ask(with_points(GOOD, BAD, help=True), with_points(GOOD, BAD), verdict())
    assert result["left_out"] and as_text(result).startswith(HELP)


def test_the_summary_uses_what_the_model_claimed_and_counts_dropped_points():
    bad = with_points(GOOD, BAD)
    left = [bad, bad, verdict()]
    question = {"text": "Is there a God?", "find": [], "cover": "part"}
    row = record(question, lambda *_: left.pop(0), lambda *_: RESULTS)
    text = summary([row])
    assert "only part of it, when it does: 0 of 1" in text
    assert "Shown with a point left out: 1 of 1" in text


def test_the_last_check_asks_the_service_for_its_own_format(service):
    service.reply = with_points(GOOD, BAD)
    answer("Is there a God?", local_model(service.address), lambda *_: RESULTS)
    forms = [body["response_format"]["json_schema"]["schema"] for body in service.asked]
    assert ["show" in form["properties"] for form in forms] == [False, False, True]


OLD_RULE = reply(quote="fasting is necessary from midnight", number=1, text="You must fast from midnight.")
NEW_RULE = reply(quote="The fast is now one hour", number=1, text="A library note says so.")


def test_a_note_that_an_answer_passes_over_is_asked_about_and_goes_first():
    result = ask(OLD_RULE, noted())
    assert [point["text"] for point in result["points"]] == [
        "A library note says that it is now an hour.",
        "You must fast from midnight.",
    ]
    assert not result["unused_note"] and UNUSED_NOTE not in as_text(result)


@pytest.mark.parametrize(
    "second",
    [
        NO_NOTE,
        "not JSON",
        noted(2),
        noted("one"),
        noted(quote="The fast is now two hours"),
        noted(quote="fasting is necessary from midnight"),
        noted(text="library note, one hour"),
        noted(text="A library note says that you no longer have to fast."),
    ],
)
def test_a_note_that_is_still_passed_over_is_pointed_out_and_nothing_is_lost(second):
    result = ask(OLD_RULE, second)
    assert [point["text"] for point in result["points"]] == ["You must fast from midnight."]
    text = as_text(result)
    assert text.startswith(UNUSED_NOTE) and "Our note: The fast is now one hour." in text


def test_a_point_from_a_note_always_says_so():
    result = ask(OLD_RULE, noted(text="The fast is now an hour."))
    assert result["points"][0]["text"] == "A library note says this: The fast is now an hour."


@pytest.mark.parametrize("error", [RuntimeError("busy"), KeyError("choices"), ValueError("not JSON")])
def test_a_service_that_fails_on_the_note_does_not_lose_the_answer(error):
    left = [OLD_RULE]

    def complete(*_):
        if not left:
            raise error
        return left.pop()

    result = answer("Must I fast?", complete, lambda *_: RESULTS)
    assert result["coverage"] == "full" and result["unused_note"]


def test_the_model_is_only_asked_about_notes_that_no_point_uses():
    assert ask(NEW_RULE)["noted"] == ""
    assert ask(reply())["noted"] == ""  # The quoted passage has no note.
    says_it = "The Baltimore Catechism says midnight, but a library note says that this has changed."
    assert ask(reply(quote="fasting is necessary from midnight", number=1, text=says_it))["noted"] == ""


def point(text="Aquinas says so.", quotes=None, notes=()):
    return {"text": text, "note": quotes, "notes": list(notes)}


def test_a_used_note_covers_only_one_that_says_no_more():
    short = {**NOTE, "text": "The fast is now one hour long."}
    longer = {**NOTE, "text": f"{NOTE['text']} The sick may receive even within that time."}
    assert unused_notes([point(quotes=NOTE, notes=[NOTE]), point(notes=[short])]) == []
    assert unused_notes([point(quotes=NOTE, notes=[NOTE]), point(notes=[longer])]) == [longer]


def test_one_used_note_does_not_hide_another_on_the_same_passage():
    other = {**NOTE, "text": "Laws on marriage were replaced in 1983."}
    assert unused_notes([point(quotes=NOTE, notes=[NOTE, other])]) == [other]
    speaks = "The catechism says midnight, but a library note says that this has changed."
    assert unused_notes([point(speaks, notes=[NOTE])]) == []
    assert unused_notes([point(speaks, notes=[NOTE, other])]) == [NOTE, other]


def test_a_note_on_the_rest_of_the_article_counts_too():
    reply_1 = passage("summa/3/80/8/reply-1", "The sick are excused from the common fast.", "reply")
    body = passage("summa/3/80/8/answer", "One should fast from midnight.", "answer", [NOTE])
    said = reply(quote="sick are excused from the common fast", number=1, text="Aquinas excuses the sick.")
    left = [said, NO_NOTE]
    search = lambda *_: [{"passage": reply_1, "related": [body]}]  # noqa: E731
    assert answer("Must I fast?", lambda *_: left.pop(0), search)["unused_note"]


def from_note(note_text, quote, text):
    """Whether a point from a note is shown, when the note has these words."""
    old = passage("baltimore-2/254", "To be fasting is necessary from midnight.", notes=[{**NOTE, "text": note_text}])
    left = [OLD_RULE, noted(quote=quote, text=text)]
    search = lambda *_: [{"passage": old, "related": []}]  # noqa: E731
    return len(answer("Must I fast?", lambda *_: left.pop(0), search)["points"]) == 2


@pytest.mark.parametrize(
    "text",
    [
        "The Church no longer asks for this fast.",
        "The fast is not binding.",
        "The Church does not teach that the fast is binding.",
        "The Church has ceased to ask for this fast.",
        "The Church used to ask for this fast.",
        "The Church rejects the idea that the fast is binding.",
        "The Church has given up this fast.",
        "The Church now allows breakfast.",
    ],
)
def test_a_note_that_says_a_teaching_holds_cannot_be_turned_around(text):
    still, quote = "The Church still teaches that the fast is binding.", "still teaches that the fast"
    assert not from_note(still, quote, text)
    assert from_note(still, quote, "The Church still teaches that the fast is binding.")


@pytest.mark.parametrize(
    "note, quote, text",
    [
        (NOTE["text"], "The fast is now one hour", "The fast has changed, and is now one hour."),
        ("Current law sets a fast of one hour.", "Current law sets a fast", "The fast is now an hour."),
        ("Such a marriage is no longer barred.", "marriage is no longer barred", "It is not barred any more."),
    ],
)
def test_a_note_that_says_something_changed_can_be_used(note, quote, text):
    assert from_note(note, quote, text)


@pytest.mark.parametrize("together", [False, True])
def test_a_point_from_a_shared_note_goes_with_the_quoted_passage(together):
    other = {**NOTE, "text": "Laws on marriage were replaced in 1983."}
    precepts = passage("baltimore-2/389", "There are six chief commandments.", notes=[NOTE, other])
    results = [{"passage": precepts, "related": []}, {"passage": FAST, "related": []}]
    if together:
        results = [{"passage": precepts, "related": [FAST]}]
    left = [reply(quote="fasting is necessary from midnight", number=1 if together else 2, text="You must fast."), noted()]
    point = answer("Must I fast?", lambda *_: left.pop(0), lambda *_: results)["points"][0]
    assert [p["id"] for p in point["passages"]] == [FAST["id"]]
    assert (other in point["notes"]) == together


def test_the_point_that_names_what_was_asked_goes_first():
    text = "Marriage is invalid up to the fourth degree. Marriage of second cousins is not barred."
    old = passage("baltimore-2/254", "To be fasting is necessary from midnight.", notes=[{**NOTE, "text": text}])
    points = [
        {"note": 1, "quote": "invalid up to the fourth degree", "text": "A library note says up to the fourth."},
        {"note": 1, "quote": "of second cousins is not barred", "text": "Second cousins are not barred."},
    ]
    left = [OLD_RULE, json.dumps({"check": "", "points": points})]
    search = lambda *_: [{"passage": old, "related": []}]  # noqa: E731
    result = answer("Can I marry my second cousin?", lambda *_: left.pop(0), search)
    assert result["points"][0]["text"] == "A library note says this: Second cousins are not barred."


def test_the_model_is_told_the_source_and_authority_of_each_note():
    asked = []

    def complete(messages, *_):
        asked.append(messages[-1]["content"])
        return OLD_RULE if len(asked) == 1 else NO_NOTE

    answer("Must I fast?", complete, lambda *_: RESULTS)
    assert "1. On baltimore-2/254: The fast is now one hour. (Code of Canon Law, can. 919; authority: discipline)" in asked[1]


def test_the_notes_that_every_canon_has_do_not_set_off_the_check():
    lines = (LIBRARY / "trent/passages/passages.jsonl").read_text("utf-8").splitlines()
    canons = [p for p in map(json.loads, lines) if p.get("kind") == "canon"]
    assert canons
    for canon in canons:
        general = [n for n in canon["notes"] if n["text"].startswith(ABOUT_CANONS)]
        assert len(general) == len(ABOUT_CANONS), canon["id"]
        assert unused_notes([point(notes=general)]) == []
