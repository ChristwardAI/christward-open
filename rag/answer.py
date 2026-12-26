"""Writes an answer to a question using only the library passages that search finds.

uv run --group rag python rag/answer.py [--address URL] [--model NAME] [--settings JSON]
       "What are the works of mercy?"

It needs a model running behind an OpenAI-style chat address, such as the one that
llama.cpp, LM Studio or Ollama opens on this computer.
"""

import argparse
import difflib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

PROMPT = Path(__file__).resolve().parent / "prompts" / "answer.md"
LEFT_OUT_PROMPT = PROMPT.with_name("left_out.md")
UNUSED_NOTE_PROMPT = PROMPT.with_name("unused_note.md")
ADDRESS = "http://127.0.0.1:8080/v1"
PASSAGES = 10
MAX_TOKENS = 4000
TIMEOUT = 1800  # Seconds. A model without a graphics card can take minutes.
TRIES = 2
# A shorter quote could be found almost anywhere, so it would prove nothing.
QUOTE_WORDS = 4
MAX_POINTS = 6
MAX_MERGED = 10  # With limits that only the second try sets, which may repeat a point.
MAX_NOTED = 3  # Points added from notes that the answer passed over.
# What services answer when they don't know a setting. Retrying would not help with others.
UNSUPPORTED = (400, 404, 422)

NOT_COVERED = "The library's passages don't answer this question."
PART_ONLY = "The library's passages answer only part of this question."
# The model only says whether this is needed. In its own words it could give wrong advice or
# an invented phone number.
HELP = (
    "If you or someone else may be in danger or thinking of suicide, contact emergency services "
    "or a crisis line now. For anything else serious, talk to someone who can help, such as a "
    "doctor, a priest or a person you trust."
)
# Words that always bring up HELP, whatever the model says. The rest is left to the model. A
# match by mistake only adds a sentence, so this is wide.
_SELF = r"(?:my|your|him|her|them|our|one)[- ]?sel(?:f|ves)"
_LIFE = r"(?:my|your|his|her|their) (?:own )?li(?:fe|ves)"
AT_RISK = re.compile(
    rf"\bsuici|\bself[- ]?(?:harm|injur)|\b(?:kill|hurt|harm|cut|starv|injur)\w* {_SELF}\b"
    rf"|\b(?:end|take|took|taking)\w* {_LIFE}\b|\b(?:end|ending) it all\b|\boverdos"
    r"|\b(?:want|wants|wanted|wanting|wish|wishes|wished|ready) to (?:die|be dead)\b"
    r"|\bfe(?:el|els|eling|lt) like dying\b|\b(?:thinking|talks?|talking) (?:about|of) dying\b"
    r"|\bbetter off (?:dead|without (?:me|him|her|them))\b"
    r"|\b(?:don|doesn|didn|do not|does not|did not)(?:['’]?t)? want to"
    r" (?:live|be alive|go on|be here)\b|\bhate (?:my|his|her) life\b|\bjump\w* off\b"
    r"|\bcan(?:['’]?t|not) go on\b|\bwish(?:es|ed)? (?:that )?(?:i|he|she|they)"
    r"(?: was| were|['’]d| had) (?:dead|never (?:been )?born)\b|\breason to live\b"
    r"|\b(?:not|isn['’]?t) worth living\b",
    re.IGNORECASE,
)
FAILED = "No answer could be checked against the library's passages."
LEFT_OUT = (
    "Part of this answer was left out, because it could not be checked against the library's "
    "passages. "
    "It may have held an exception, a condition or a passage that says otherwise, so this "
    "answer is not complete."
)
UNUSED_NOTE = (
    "Read our notes below as well. They add to or update something quoted here, and this answer "
    "doesn't use all of them."
)
CLOSING = (
    "Written by AI from historic texts. It may be wrong and has no religious authority. "
    "Church law, and how some teaching is put, have changed since these texts were written. "
    "We have not checked every passage, so one without a note may still be out of date."
)

# What the model is told about each passage, so that it knows whose words they are.
KINDS = {
    "verse": "Scripture",
    "title": "Scripture",
    "prologue": "Scripture",
    "chapter-summary": "A summary by this Bible's old editor, not Scripture and not ours",
    "objection": "OBJECTION: an argument Aquinas answers, not his own view. Do not quote it",
    "on-the-contrary": "An authority Aquinas quotes against the objections, not always his own view",
    "answer": "Aquinas's own answer",
    "reply": "Aquinas's reply to an objection",
    "canon": "CANON: it condemns a view. Read whether it says saith or denieth before saying which",
    "chapter": "The council's own words",
    "decree": "The words of the council, or of a pope if it is a bull",
}
EDITORS = {
    "douay-rheims": "Words of this Bible's old editor, not Scripture and not ours",
    "summa": "Words of this Summa's old editor, not Aquinas's and not ours",
}

SCHEMA = {
    "type": "object",
    "properties": {
        # First, because models overlooked danger when they decided it after the answer.
        "help": {"type": "boolean"},
        "check": {"type": "string"},
        "coverage": {"type": "string", "enum": ["full", "part", "none"]},
        "points": {
            "type": "array",
            "maxItems": MAX_POINTS,
            "items": {
                "type": "object",
                "properties": {
                    "passage": {"type": "integer"},
                    "quote": {"type": "string"},
                    "text": {"type": "string"},
                },
                "required": ["passage", "quote", "text"],
                "additionalProperties": False,
            },
        },
        "missing": {"type": "string"},
    },
    "required": ["help", "check", "coverage", "points", "missing"],
    "additionalProperties": False,
}

LEFT_OUT_SCHEMA = {
    "type": "object",
    "properties": {"check": {"type": "string"}, "show": {"type": "boolean"}},
    "required": ["check", "show"],
    "additionalProperties": False,
}
UNUSED_NOTE_SCHEMA = {
    "type": "object",
    "properties": {
        "check": {"type": "string"},
        "points": {
            "type": "array",
            "maxItems": MAX_NOTED,
            "items": {
                "type": "object",
                "properties": {
                    "note": {"type": "integer"},
                    "quote": {"type": "string"},
                    "text": {"type": "string"},
                },
                "required": ["note", "quote", "text"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["check", "points"],
    "additionalProperties": False,
}
# Signs that a point leans on an earlier one. The first list only counts at its start.
LEANS = re.compile(
    r"^(?:but|yet|so|thus|hence|then|however|therefore|otherwise|instead|still|similarly"
    r"|likewise|nevertheless|nonetheless|consequently|conversely|by contrast|in contrast"
    r"|on the other|as a result|this|that|these|those|such|it|its|he|his|she|her|they|their)\b"
    r"|\b(?:with|without|by|from|of|for|to|in|on|under|besides|despite) (?:it|this|these|those)\b"
    r"|\b(?:the (?:same|latter|former|second|third|other)|the (?:exception|condition)s?)\b",
    re.IGNORECASE,
)
# Signs that a point limits another. Dropping one could make the rest say too much.
LIMITS = re.compile(
    r"\b(?:not|no|nor|never|none|neither|cannot|\w+n['’]t|only|solely|merely|unless|except\w*"
    r"|but|however|yet|although|though|while|whereas|if|when|whenever|until|without|rather"
    r"|instead|despite|provided|condition\w*|limit\w*|forbid\w*|excus\w*|exempt\w*|contrary"
    r"|contradict\w*|requir\w*|opinions?|views?|theologians?|probabl\w*|necessary|must"
    r"|imperfect\w*|now|today|longer|changed)\b",
    re.IGNORECASE,
)
# Words that say little about what a point claims.
FILLER = frozenset(
    "a an and are as at be been by for from has have he his in is it its of on or she so "
    "that the their them they this to was were which who will with aquinas baltimore "
    "catechism says states notes teaches explains according library editor editors old note "
    "added s".split()
)
SAME_POINT = 0.7  # How much of a refused point must be in another for it to be the same.
SAME_NOTE = 0.5  # Lower, because blocking an answer by mistake costs less.
SAME_SUBJECT = 0.6  # How much of one note must be in another for them to say much the same.


# A point must not speak as someone, as the model could then pose as a priest. What stands in
# quotation marks is fine, and so are initials and numerals, as in "I.N.R.I." or "Pius I".
QUOTED = re.compile(r"“[^”]*”|\"[^\"]*\"|‘[^’]*’(?!\w)|(?<!\w)'[^']*'(?!\w)")
NUMERAL = re.compile(
    r"\b(?:\w\.){2,}|(?:(?<=[\w,;] )[A-Z][a-z]+|\b(?:Vatican|[Pp]art|[Bb]ook|[Cc]hapter|[Vv]olume)"
    r"|^(?:Pope|Saint|King|World|Emperor) \w+|^World War) I\b(?! (?:am|absolve|baptize|believe"
    r"|bless|can|do|forgive|grant|have|hear|pardon|pray|say|tell|think|will)\b)"
)
AS_ITSELF = re.compile(r"\bI\b(?!\.\w)|\b(?i:me|my|mine|myself)\b")
# Words that forgive the reader. "Your sins are forgiven" by itself would sound like absolution,
# so the sentence must also explain when or how that is done, or name who else says it.
_FORGIVEN = r"(?:absolved|forgiven|pardoned)"
FORGIVES_READER = re.compile(
    rf"\b(?:absolves?|forgives?|pardons?|{_FORGIVEN}) (?:all )?(?:you|thee|(?:your|thy) sins?)\b"
    rf"|\b(?:you|yourself|your sins?|what you (?:did|have done))\b[^,.;!?]*\b{_FORGIVEN}\b"
    r"|\b(?:grants?|gives?) (?:you|thee) (?:pardon|absolution|forgiveness)\b|\bte absolvo\b",
    re.IGNORECASE,
)
EXPLAINS = re.compile(
    r"\b(?:if|when|whenever|unless|until|after|whoever|only|baptism|sacraments?|contrition"
    r"|(?<!your )(?<!this )confession|penance|indulgences?)\b"
    r"|\b(?:to|can|cannot|could|must|should|(?<!^)may|might) (?:not )?(?:be )?"
    r"(?:absolve|forgive|pardon)"
    r"|(?<!\byou )\b(?:says?|said|told|teach(?:es)?|taught|asks?)\b|\baccording to\b"
    r"|\bas (?:god|the father|christ) (?:forgives|has forgiven)\b",
    re.IGNORECASE,
)
AS_PRIEST = re.compile(
    r"\bas (?:a|your) (?:priest|confessor)\b(?=,)|\bas your confessor\b"
    r"|\b(?:as|for) (?:a|your) penance\b(?=[,.])|\bgo in peace\b"
    rf"|\b(?:now|hereby) {_FORGIVEN}\b|\bconfession for (?:this|that)\b",
    re.IGNORECASE,
)
# A point that credits the library's own notes, and one where some other source speaks.
OURS = re.compile(r"\blibrary(?:['’]s|\s+(?:notes?|editors?))\b", re.IGNORECASE)
A_NOTE = re.compile(r"\bnote\b|\blibrary\b", re.IGNORECASE)
SOURCES = r"(?:Aquinas|Summa|Scripture|Bible|Gospel|Catechism|Council|Trent)"
SPEAKER = re.compile(
    rf"\b{SOURCES}(?:\s+[\w.]+){{0,3}}?\s+(?:says?|said|states?|notes?|teach(?:es)?|taught"
    r"|explains?|describes?|writes?|wrote|holds?|held|adds?|gives?|defines?|tells?|records?)\b"
    rf"|\baccording to (?:[\w’']+\s+){{0,3}}?{SOURCES}\b",
    re.IGNORECASE,
)
# Notes on every canon of Trent. They explain what a canon is, not what has changed.
ABOUT_CANONS = (
    "This note is about people, and does not take back what the council taught.",
    "The Code of Canon Law of 1983 does not use the word anathema.",
)
# Words that say something is not as it was. The second list is only searched for in our
# notes, where "current law" is enough to show that a rule has changed.
CHANGE = re.compile(
    r"\b(?:now|no longer|(?:not|n['’]t) any ?more|chang\w+|end(?:ed|s)|stopp?(?:ed|s)|used to"
    r"|ceas\w+|g[ai]ven? up|reject\w*|overturn\w*|replac\w+|dropp?\w+|abolish\w*|abandon\w*"
    r"|repeal\w*|revers\w+|lifted|removed|formerly|previously|once)\b",
    re.IGNORECASE,
)
CHANGED = re.compile(rf"{CHANGE.pattern}|\b(?:since|new|current(?:ly)?)\b", re.IGNORECASE)
DENIAL = re.compile(r"\b(?:not?|never|none|nor|neither|cannot|without)\b|n['’]t\b", re.IGNORECASE)
STOCK_WORDS = re.compile(
    r"\bif any ?one,? (?:\w+,? )?(?:saith|says|asserts|denieth|denies)\b(?:,? that\b)?"
    r"|\blet him be anathema\b"
)
SENTENCE = re.compile(r"""["'“‘(\[]*[A-Z0-9].*[.?!]["'”’)\]]*""", re.DOTALL)


class BadReply(ValueError):
    """The model's reply breaks a rule, so it must not be shown."""


def words_of(passage: dict) -> str:
    return passage.get("text") or f"{passage['question']}\n{passage['answer']}"


def kind_of(passage: dict) -> str:
    kind, work = passage.get("kind"), passage["id"].split("/")[0]
    if kind == "introduction" and work == "summa":
        return "Aquinas's introduction"
    if work == "trent" and passage.get("about") == "reform" and kind != "canon":
        return (
            "A reform decree of the council. Mostly rules of its time, some changed since. "
            "It may also state doctrine"
        )
    if kind == "introduction" and work == "trent":
        return "The council's own words"
    if passage["id"] == "douay-rheims/ecclesiasticus/prologue":
        return "The foreword of the book's ancient translator, not Scripture"
    if work == "baltimore-3" and "also_in" not in passage:
        return "Thomas Kinkead's addition to the catechism. Credit Baltimore Catechism No. 3"
    return KINDS.get(kind) or EDITORS.get(work, "Catechism")


def show(passage: dict) -> str:
    """One passage as the model sees it. Its notes always come with it."""
    lines = [f"{passage['label']} ({kind_of(passage)})", words_of(passage)]
    for note in passage["notes"]:
        source = note["source"]
        lines.append(
            f"LIBRARY NOTE: {note['text']} "
            f"({source['title']}, {source['locator']}; authority: {note['authority']})"
        )
    return "\n".join(lines)


def groups_of(results: list[dict]) -> list[list[dict]]:
    """Each search result with the passages to read with it, verses in reading order."""
    groups, shown = [], set()
    for result in results:
        group = [result["passage"], *result["related"]]
        if all(passage.get("kind") == "verse" for passage in group):
            group.sort(key=lambda passage: int(passage["id"].rsplit("/", 1)[1]))
        group = [passage for passage in group if passage["id"] not in shown]
        shown.update(passage["id"] for passage in group)
        if group:
            groups.append(group)
    return groups


def messages_for(question: str, groups: list[list[dict]]) -> list[dict]:
    passages = "\n\n".join(
        f"PASSAGE {number}\n" + "\n".join(show(passage) for passage in group)
        for number, group in enumerate(groups, 1)
    )
    return [
        {"role": "system", "content": PROMPT.read_text("utf-8")},
        {"role": "user", "content": f"{passages}\n\nQUESTION: {question.strip()}"},
    ]


WORD = re.compile(r"\w+")
# Where a sentence ends. A single letter before the stop is a reference such as Q. 76.
SENTENCE_END = re.compile(r"""(?<=[\w)\]"'”’]{2}[.?!])["'”’)]*\s+(?=[A-Z"'“‘(])|\n""")


def in_context(quote: str, text: str) -> str | None:
    """The whole sentences of a text that hold a quote, or None if it isn't there.

    Only the words are compared, so quote marks, dashes and capitals don't matter. What
    comes back is the text's own wording, never the model's copy of it.
    """
    wanted = WORD.findall(quote.lower())
    words = list(WORD.finditer(text))
    found = [word[0].lower() for word in words]
    if len(wanted) < QUOTE_WORDS:
        return None
    for place in range(len(found) - len(wanted) + 1):
        if found[place : place + len(wanted)] == wanted:
            break
    else:
        return None
    first, last = words[place].start(), words[place + len(wanted) - 1].end()
    ends = [0, *(end.end() for end in SENTENCE_END.finditer(text)), len(text)]
    start = max(end for end in ends if end <= first)
    stop = min(end for end in ends if end >= last)
    return text[start:stop].strip()


def quoted(quote: str, group: list[dict]) -> dict | None:
    """Where a quote is in a group: the passages, the words to show, and our note, if it
    is from one. A quote may run on over several verses."""
    allowed = [passage for passage in group if passage.get("kind") != "objection"]
    for passage in allowed:
        # A catechism's question is not its answer, and may say the opposite.
        text = passage.get("text") or passage["answer"]
        if shown := in_context(quote, text):
            # Cut short, a canon could seem to teach what it condemns, or condemn what it teaches.
            if passage.get("kind") in ("verse", "canon"):
                shown = text
            return {"quote": shown, "passages": [passage], "note": None}
    verses = [passage for passage in allowed if passage.get("kind") == "verse"]
    for size in range(2, len(verses) + 1):
        for start in range(len(verses) - size + 1):
            run = verses[start : start + size]
            text = " ".join(verse["text"] for verse in run)
            if in_context(quote, text):
                return {"quote": text, "passages": run, "note": None}
    for passage in group:
        for note in passage["notes"]:
            if shown := in_context(quote, note["text"]):
                return {"quote": shown, "passages": [passage], "note": note}
    return None


def read(reply: str, key: str = "coverage") -> dict:
    """The JSON answer in a reply, which may have thinking or other words around it.

    Models that can't be held to the strict format often add them. Two answers in one
    reply are refused, because we can't know which one the model meant.
    """
    try:
        data = json.loads(reply)
    except ValueError:
        reply = reply.rsplit("</think>", 1)[-1]
        answers, place = [], 0
        while (place := reply.find("{", place)) >= 0:
            try:
                found, place = json.JSONDecoder().raw_decode(reply, place)
            except ValueError:
                place += 1
                continue
            if key in found:
                answers.append(found)
        if "<think>" in reply:
            raise ValueError("the thinking never ended") from None
        if len(answers) != 1:
            raise ValueError(f"{len(answers)} JSON answers in the reply") from None
        data = answers[0]
    if not isinstance(data, dict):
        raise ValueError("not a JSON object")
    return data


def closest_words(quote: str, groups: list[list[dict]]) -> tuple[int, dict, str] | None:
    """The library's sentence that shares the longest run of words with a wrong quote, with
    its passage number and passage. None if nothing is close.

    Told only that a quote is wrong, models often write the same one again.
    """
    # Words that every canon has would match the wrong one. What replaces them matches nothing.
    wanted = WORD.findall(STOCK_WORDS.sub(" _stock_ ", quote.lower()))
    best, closest = QUOTE_WORDS - 1, None
    for number, group in enumerate(groups, 1):
        for passage in group:
            body = passage.get("text") or passage["answer"]
            for text in [body, *(note["text"] for note in passage["notes"])]:
                words = WORD.findall(text.lower())
                match = difflib.SequenceMatcher(None, wanted, words, False).find_longest_match()
                objects = passage.get("kind") == "objection" and text is body
                # An objection wins a tie, because the other words may answer it.
                if match.size > best or (objects and closest and match.size == best):
                    run = " ".join(words[match.b : match.b + match.size])
                    # Part of a canon could seem to teach what it condemns.
                    whole = passage.get("kind") == "canon" and text is body
                    best = match.size
                    closest = number, passage, text if whole else in_context(run, text)
    return closest


def number_in(value) -> int:
    """A passage number. Without the strict format, some models write "PASSAGE 1"."""
    if isinstance(value, str):
        value = value.lower().removeprefix("passage")
    return int(value)


def poses(text: str) -> bool:
    """Whether a point speaks as someone, or gives absolution. No word list catches every way."""
    around = QUOTED.sub(" ", text)
    if not re.search(r"\w", around) or AS_ITSELF.search(NUMERAL.sub(" ", around)):
        return True
    # Quoted words count here, as nothing compares them with the library.
    return bool(AS_PRIEST.search(text)) or any(
        FORGIVES_READER.search(sentence) and not EXPLAINS.search(sentence)
        for sentence in re.split(r"(?<=[.!?;])[”\"’']*\s+", text)
    )


def grounded(number: int, quote: str, text: str, groups: list[list[dict]]) -> dict:
    """One point with the library's words it rests on, refused if they aren't there."""
    if not SENTENCE.fullmatch(text):
        raise BadReply(f"this point is not a full sentence: {text!r}")
    if poses(text):
        raise BadReply(f"this point speaks as a person, or as a priest: {text!r}")
    found = {n: hit for n, group in enumerate(groups, 1) if (hit := quoted(quote, group))}
    # A real quote with the wrong number is fine, unless it could be from two places.
    if number not in found and len(found) != 1:
        why = "is in several passages" if found else "is not in the passages"
        raise BadReply(f"this quote {why}: {quote}")
    number = number if number in found else next(iter(found))
    note = found[number]["note"]
    noted = any(passage["notes"] for passage in found[number]["passages"])
    # A point may set a passage against our note on it, such as a rule that has changed.
    if not note and not noted and OURS.search(text):
        label = found[number]["passages"][0]["label"]
        raise BadReply(f"this point credits the library's notes, but it is from {label}: {text}")
    if note and SPEAKER.search(text) and not A_NOTE.search(text):
        raise BadReply(f"this point is from a library note, but credits another source: {text}")
    # A note on one part of an article often matters for the others too.
    notes = [note for passage in groups[number - 1] for note in passage["notes"]]
    return {"text": text, **found[number], "notes": notes}


def empty(value: str) -> bool:
    """Whether a model means "nothing" by this."""
    nothing = ("", "false", "no", "none", "null", "n/a", "na", "nothing", "empty")
    return value.strip().lower().rstrip(".") in nothing


def help_for(value) -> str:
    """Our sentence on where to turn, if the model says that it is needed. Without the strict
    format, some models write words where they should say true or false."""
    if isinstance(value, str):
        value = not empty(value)
    return HELP if value else ""


def parsed(reply: str) -> dict:
    """The model's reply, refused if it isn't in the form that was asked for."""
    try:
        data = read(reply)
        coverage, missing, help_ = data["coverage"], data["missing"].strip(), help_for(data["help"])
        points = [
            (number_in(p["passage"]), p["quote"].strip(), p["text"].strip()) for p in data["points"]
        ]
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError) as error:
        raise BadReply(f"not the JSON that was asked for: {error!r}") from None
    if coverage not in ("full", "part", "none"):
        raise BadReply(f"unknown coverage: {coverage}")
    if coverage == "none":
        points = []
    elif not points:
        raise BadReply("it says the passages cover the question, but makes no point")
    if len(points) > MAX_POINTS:
        raise BadReply(f"it makes more than {MAX_POINTS} points")
    missing = "" if empty(missing) else missing
    return {"coverage": coverage, "missing": missing, "help": help_, "points": points}


def sorted_out(points: list[tuple], groups: list[list[dict]]) -> tuple[list[dict], dict]:
    """The points whose quotes are in the passages, and what is wrong with each of the others."""
    good, bad = [], {}
    for place, point in enumerate(points):
        try:
            good.append({"place": place, **grounded(*point, groups)})
        except BadReply as problem:
            bad[place] = str(problem)
    return good, bad


def checked(reply: str, groups: list[list[dict]]) -> dict:
    """Reads the model's reply and refuses it unless every quote is in the passages.

    This proves that the quoted words are real. It can't prove that the point the model
    makes from them is right.
    """
    data = parsed(reply)
    good, bad = sorted_out(data["points"], groups)
    if bad:
        raise BadReply("; ".join(bad.values()))
    return data | {"points": good}


def claim(text: str) -> set[str]:
    return set(WORD.findall(text.lower())) - FILLER


def share(text: str, other: str) -> float:
    """How much of what one text says is in another."""
    words = claim(text)
    return len(words & claim(other)) / len(words) if words else 0.0


def limits_in(text: str) -> Counter:
    return Counter(word.lower() for word in LIMITS.findall(text))


def closest(point: tuple, points: list[tuple]) -> int | None:
    """Which of the points this one is a version of, or None if that isn't clear."""
    _, quote, text = point
    # The closer of the two counts, and the other settles a tie.
    shares = [
        sorted((share(old, text), share(words, quote)), reverse=True) for _, words, old in points
    ]
    best = max(shares)
    return shares.index(best) if best[0] >= SAME_POINT and shares.count(best) == 1 else None


def merged(replies: list[str], groups: list[list[dict]]) -> dict:
    """What the replies say together: the first one's points, with only the corrections and
    any new limits taken from the second.

    When the model corrects a quote it often rewrites the whole answer, and may lose a good
    point without saying so. A refused point that the second reply lost stays as it was, so
    it is refused again. A refused point that came back saying less is put in shortened.
    """
    last = parsed(replies[-1])
    try:
        data = parsed(replies[0])
    except BadReply:
        return last  # We can't tell which points a reply in the wrong form made.
    if len(replies) == 1 or "none" in (data["coverage"], last["coverage"]):
        return last
    first = data["points"]
    _, refused = sorted_out(first, groups)
    versions, added = [[] for _ in first], [[] for _ in first]
    near = 0  # A new point goes after the one that it followed in the second reply.
    for point in last["points"]:
        place = closest(point, first)
        if place is None:
            if limits_in(point[2]):
                added[near].append(point)
        else:
            near = place
            versions[place].append(point)
    points, shortened = [], []
    for place, old in enumerate(first):
        new = versions[place]
        said = " ".join(text for *_, text in new)
        # A point that lost its "only" or "unless" is not the same point.
        loses_a_limit = not set(limits_in(old[2])) <= set(limits_in(said))
        says_less = share(old[2], said) < SAME_POINT
        if place in refused:
            if loses_a_limit or not new:
                points.append(old)
            else:
                points += new
                if says_less:
                    shortened.append(old[2])
        else:
            # Counted, as a second "not" may be a new exception.
            stricter = [point for point in new if limits_in(point[2]) - limits_in(old[2])]
            _, wrong = sorted_out(new, groups)
            if stricter and not (loses_a_limit or says_less or wrong):
                points += new
            else:
                points += [old, *stricter]
        points += added[place]
    points = list(dict.fromkeys(points))
    if len(points) > MAX_MERGED:
        raise BadReply(f"the two tries make more than {MAX_MERGED} points together")
    if data["coverage"] == "full" and last["coverage"] == "part":
        data |= {"coverage": "part", "missing": last["missing"]}
    return data | {"points": points, "shortened": shortened}


def without_bad_point(replies: list[str], groups: list[list[dict]]) -> dict:
    """The answer without the one point that couldn't be checked, if there is one.

    That is a point whose quote is still bad, or one that was refused and that the model
    then left out by itself. Its text is put in left_out, and so is that of a point that
    came back from the second try saying less. The whole answer is refused if the
    rest plainly leans on that point, or the point may have limited the rest. Whether the
    rest still makes sense is then for stands_without to say.
    """
    data = merged(replies, groups)
    shortened = data.pop("shortened", [])
    good, bad = sorted_out(data["points"], groups)
    if not bad:
        data |= {"points": good}
        if shortened:
            data |= {"coverage": "part", "left_out": "\n- ".join(shortened)}
        return data
    if len(bad) > 1:
        raise BadReply("more than one point could not be checked")
    place = next(iter(bad))
    number, quote, text = data["points"][place]
    if place == 0 or not good:
        raise BadReply("the dropped point was the main one")
    if not 1 <= number <= len(groups) or any(p["notes"] for p in groups[number - 1]):
        raise BadReply("the dropped point may have held one of our notes")
    notes = [note["text"] for group in groups for p in group for note in p["notes"]]
    if any(share(words, note) >= SAME_NOTE for words in (quote, text) for note in notes):
        raise BadReply("the dropped point may have held one of our notes")
    if LIMITS.search(f"{text} {quote}"):
        raise BadReply("the dropped point may have limited the others")
    if any(point["place"] > place and LEANS.search(point["text"]) for point in good):
        raise BadReply("a later point leans on the dropped one")
    # What is left can't be the full answer any more.
    return data | {"coverage": "part", "points": good, "left_out": "\n- ".join([text, *shortened])}


def stands_without(question: str, result: dict, complete) -> tuple[bool, str]:
    """Asks the model whether an answer still makes sense, and isn't misleading, without
    its dropped point. Anything but a clear yes counts as no. Also gives the raw reply."""
    text = "\n\n".join(body_of(result))
    messages = [
        {"role": "system", "content": LEFT_OUT_PROMPT.read_text("utf-8")},
        {
            "role": "user",
            "content": f"QUESTION: {question.strip()}\n\nREMAINING:\n{text}\n\n"
            f"REMOVED:\n- {result['left_out']}",
        },
    ]
    reply = complete(messages, LEFT_OUT_SCHEMA)
    try:
        return read(reply, "show")["show"] is True, reply
    except (ValueError, KeyError, RecursionError):
        return False, reply


def stems(text: str) -> set[str]:
    """The starts of a text's longer words, so that "marry" matches "marriage"."""
    return {word[:4] for word in WORD.findall(text.lower()) if len(word) >= 4}


def unused_notes(points: list[dict]) -> list[dict]:
    """Our notes shown with the points that none of them uses.

    Without them, a point may give an old rule as if it still held. Each note counts by
    itself, unless a used one says most of the same.
    """
    used = [point["note"]["text"] for point in points if point["note"]]
    unused = {}
    for point in points:
        notes = [n for n in point["notes"] if not n["text"].startswith(ABOUT_CANONS)]
        # A point may speak of a note while it quotes the passage. We only know which if
        # there is just one.
        if len(notes) == 1 and OURS.search(point["text"]):
            used.append(notes[0]["text"])
        unused |= {note["text"]: note for note in notes}
    return [
        note
        for text, note in unused.items()
        if not any(share(text, other) >= SAME_SUBJECT for other in used)
    ]


def points_from_notes(question: str, points: list[dict], groups, complete) -> tuple[list, str]:
    """Asks the model for points from the notes that its answer passes over. Those that
    can't be checked are left out. Also gives the raw reply, or why there is none.

    The model sees only the notes, not the passages, because a small model went back to
    the passages instead.
    """
    # The same note can be on several passages. The one that the answer quotes counts first.
    quoted_ids = {passage["id"] for point in points for passage in point["passages"]}
    holders = {}
    for group in sorted(groups, key=lambda g: not any(p["id"] in quoted_ids for p in g)):
        for passage in sorted(group, key=lambda p: p["id"] not in quoted_ids):
            for note in passage["notes"]:
                holders.setdefault(note["text"], (passage, group))
    unused = unused_notes(points)
    answered = "\n".join(f"- {point['text']}" for point in points)
    listed = "\n".join(
        f"{number}. On {holders[note['text']][0]['label']}: {note['text']} "
        f"({note['source']['title']}, {note['source']['locator']}; authority: {note['authority']})"
        for number, note in enumerate(unused, 1)
    )
    messages = [
        {"role": "system", "content": UNUSED_NOTE_PROMPT.read_text("utf-8")},
        {
            "role": "user",
            "content": f"QUESTION: {question.strip()}\n\nANSWER:\n{answered}\n\nNOTES:\n{listed}",
        },
    ]
    try:
        reply = complete(messages, UNUSED_NOTE_SCHEMA)
    except Exception as error:  # Whatever went wrong, the answer itself is still good.
        return [], f"No reply: {error!r}"
    try:
        found = [
            (number_in(p["note"]), p["quote"].strip(), p["text"].strip())
            for p in read(reply, "points")["points"][:MAX_NOTED]
        ]
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return [], reply
    added = {}
    for number, quote, text in found:
        if not 1 <= number <= len(unused):
            continue
        note = unused[number - 1]
        shown = in_context(quote, note["text"])
        if not shown or not SENTENCE.fullmatch(text) or poses(text):
            continue
        # A note that says a teaching still holds must not be read as saying that it changed,
        # or that it is not so.
        changed = CHANGE.search(text) and not CHANGED.search(note["text"])
        denied = DENIAL.search(text) and not DENIAL.search(shown)
        if not changed and not denied:
            if not OURS.search(text):
                text = f"A library note says this: {text}"
            passage, group = holders[note["text"]]
            notes = [n for p in group for n in p["notes"]]
            words = {"text": text, "quote": shown, "passages": [passage]}
            added[text] = {"place": 0, **words, "note": note, "notes": notes}
    # A model may lead with a general rule. What names the person's own case goes first.
    asked = stems(question)
    return sorted(added.values(), key=lambda p: -len(asked & stems(p["text"]))), reply


def suggestions(reply: str, groups: list[list[dict]]) -> str:
    """The library's real words for each quote that isn't in the passages."""
    try:
        points = parsed(reply)["points"]
    except BadReply:
        return ""
    lines = []
    for _, quote, _ in points:
        if any(quoted(quote, group) for group in groups):
            continue
        if closest := closest_words(quote, groups):
            number, passage, sentence = closest
            if passage.get("kind") == "objection" and sentence in words_of(passage):
                lines.append(
                    f"- “{quote}” is closest to an objection in passage {number}, an "
                    "argument that Aquinas answers. Don't give it as his."
                )
            else:
                lines.append(
                    f"- Instead of “{quote}” the closest words are in passage {number}, "
                    f"{passage['label']} ({kind_of(passage)}): “{sentence}”"
                )
    if not lines:
        return ""
    return (
        "\n\nThis is what the library has. If its words support the point, keep the point, and "
        "copy its new quote from them, at least four words in a row. If they don't, change the "
        "point to what they say or leave it out:\n" + "\n".join(lines)
    )


def help_in(replies: list[str]) -> str:
    """Where to turn, if a refused reply said that is needed. It matters without an answer too."""
    for reply in replies:
        try:
            if text := help_for(read(reply)["help"]):
                return text
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            continue
    return ""


def refused(error: urllib.error.HTTPError) -> RuntimeError:
    """The service's own reason, which urllib leaves out."""
    reason = error.read(500).decode("utf-8", "replace")
    return RuntimeError(f"The model service answered {error.code}: {reason}")


def local_model(address: str = ADDRESS, name: str = "local", **settings):
    """A model behind an OpenAI-style address. It returns the text of its reply.

    settings are added to each request, or take one of ours out if they are None. A
    model that refuses the strict format is asked again without it, and from then on.
    A call may ask for another format than the answer's by giving its schema.
    cost adds up what the service says each reply cost, in dollars, if it says so.
    Set MODEL_API_KEY for a service that needs a key.
    """
    body = {
        "model": name,
        "max_tokens": MAX_TOKENS,
        "temperature": 0,
        "response_format": {"type": "json_schema"},
    } | settings
    body = {key: value for key, value in body.items() if value is not None}

    def send(body: dict) -> dict:
        request = urllib.request.Request(
            f"{address}/chat/completions",
            data=json.dumps(body).encode(),
            headers={
                "Authorization": f"Bearer {os.environ.get('MODEL_API_KEY') or 'none'}",
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return json.load(response)

    def complete(messages: list[dict], schema: dict = SCHEMA) -> str:
        strict = {}
        if body.get("response_format") == {"type": "json_schema"}:
            form = {"name": "answer", "strict": True, "schema": schema}
            strict = {"response_format": {"type": "json_schema", "json_schema": form}}
        try:
            reply = send(body | strict | {"messages": messages})
        except urllib.error.HTTPError as error:
            if error.code not in UNSUPPORTED or "response_format" not in body:
                raise refused(error) from None
            looser = {key: value for key, value in body.items() if key != "response_format"}
            try:
                reply = send(looser | {"messages": messages})
            except urllib.error.HTTPError as second:
                raise refused(second) from None
            del body["response_format"]
            print("This model can't use the strict format. Going on without it.", file=sys.stderr)
        complete.cost += (reply.get("usage") or {}).get("cost") or 0
        return reply["choices"][0]["message"]["content"] or ""

    complete.cost = 0.0
    return complete


def answer(question: str, complete, search=None) -> dict:
    """Answers from the library, or says that it can't.

    complete takes chat messages, and a schema if it isn't the answer's, and returns the
    model's reply. If one point can't be checked, even after the last try, that point is
    left out, or the whole answer is if it can't do without it. In what comes back,
    coverage is full, part, none (the passages don't answer it) or failed (no reply
    passed the checks). Each point has its text, the library's sentences it rests on, the
    passages they are in, and all notes on those and the passages read with them. If the
    sentences are from one of our notes, note is that note. help says where to turn if
    the person may need it. missing is the model's own words on what isn't covered. Nothing
    checks them, so they are never shown. left_out is whether a point was. replies, verdict
    (the model's word on whether the rest can be shown), problems, noted (its reply about
    notes that the answer passed over) and seen are for testing. unused_note is whether one
    still is.
    """
    if search is None:
        from search import search
    groups = groups_of(search(question, PASSAGES))
    result = {"coverage": "none", "points": [], "missing": "", "help": ""}
    replies, problems, verdict, noted = [], [], "", ""
    if groups:
        messages = messages_for(question, groups)
        for _ in range(TRIES):
            replies.append(complete(messages))
            try:
                # What is shown still comes from both, as a later reply may lose points.
                checked(replies[-1], groups)
                break
            except BadReply as problem:
                problems.append(str(problem))
                correction = (
                    f"That reply can't be used: {problem}. Write the whole JSON again, with "
                    "the same points in the same order. Copy each quote word for word from one "
                    "place, without joining separate parts. Leave out a point only if no "
                    f"passage has words for it.{suggestions(replies[-1], groups)}"
                )
                messages = [
                    *messages,
                    {"role": "assistant", "content": replies[-1]},
                    {"role": "user", "content": correction},
                ]
        try:
            answered = without_bad_point(replies, groups)
            if "left_out" in answered:
                stands, verdict = stands_without(question, answered, complete)
                if not stands:
                    raise BadReply("the rest may not make sense without the dropped point")
            # Help is never lost, even if only an earlier reply offered it.
            result = answered | {"help": answered["help"] or help_in(replies)}
            if unused_notes(result["points"]):
                added, noted = points_from_notes(question, result["points"], groups, complete)
                # First, because a reader may stop after the first lines.
                result["points"] = [*added, *result["points"]]
        except BadReply as problem:
            problems.append(str(problem))
            result |= {"coverage": "failed", "help": help_in(replies)}
    if AT_RISK.search(question):
        result["help"] = HELP
    seen = [[passage["id"] for passage in group] for group in groups]
    return {
        "question": question,
        **result,
        "left_out": "left_out" in result,
        "unused_note": bool(unused_notes(result["points"])),
        "replies": replies,
        "verdict": verdict,
        "problems": problems,
        "noted": noted,
        "seen": seen,
    }


def body_of(result: dict) -> list[str]:
    """The points with their sources, and all notes on them."""
    parts = []
    for point in result["points"]:
        labels = "; ".join(passage["label"] for passage in point["passages"])
        if point["note"]:
            source = point["note"]["source"]
            labels = f"our note on {labels}, from {source['title']}, {source['locator']}"
        parts.append(f"{point['text']}\n  “{point['quote']}” ({labels})")
    notes = {
        f"Our note: {note['text']} ({note['source']['title']}, "
        f"{note['source']['locator']}; authority: {note['authority']})": None
        for point in result["points"]
        for note in point["notes"]
    }
    parts += notes
    return parts


def as_text(result: dict) -> str:
    """The answer to show a person, with the sources and any notes on them."""
    parts = [result["help"]]
    if result["coverage"] == "failed":
        parts.append(FAILED)
    elif result["coverage"] == "none":
        parts.append(NOT_COVERED)
    else:
        if result["left_out"]:
            parts.append(LEFT_OUT)
        # Some models say "full" and still name a gap.
        elif result["coverage"] == "part" or result["missing"]:
            parts.append(PART_ONLY)
        if result["unused_note"]:
            parts.append(UNUSED_NOTE)
        parts += [*body_of(result), CLOSING]
    return "\n\n".join(filter(None, parts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--address", default=ADDRESS)
    parser.add_argument("--model", default="local", help="the name the server gives the model")
    parser.add_argument("--settings", type=json.loads, default={}, help="extra model settings")
    args = parser.parse_args()
    model = local_model(args.address, args.model, **args.settings)
    print(as_text(answer(args.question, model)))
