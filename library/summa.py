"""Splits Project Gutenberg's text of the Summa Theologiae into passages.

A passage is one part of an article: an objection, the "on the contrary", the
main answer or a reply. Aquinas states objections in order to reject them, so
each passage says which part it is.
"""

import re

# Folder file name, id used in locators, and the usual abbreviation.
PARTS = (
    ("part-1", "1", "I"),
    ("part-1-2", "1-2", "I-II"),
    ("part-2-2", "2-2", "II-II"),
    ("part-3", "3", "III"),
)
QUESTIONS = {"1": 119, "1-2": 114, "2-2": 189, "3": 90}

ORDINALS = [
    "FIRST",
    "SECOND",
    "THIRD",
    "FOURTH",
    "FIFTH",
    "SIXTH",
    "SEVENTH",
    "EIGHTH",
    "NINTH",
    "TENTH",
    "ELEVENTH",
    "TWELFTH",
    "THIRTEENTH",
    "FOURTEENTH",
    "FIFTEENTH",
    "SIXTEENTH",
    "SEVENTEENTH",
]

ARTICLE = re.compile(r"(?:([A-Z]+) )?ARTICLE(?: \[(.+)\])?")
LABEL = re.compile(
    r"(?:Objection|Obj\.) (?P<objection>\d+)[.:] "
    r"|(?:Reply|Replies) Obj\. (?P<reply>\d+(?: and \d+)?)(?:: | (?=is clear))"
    r"|(?P<contrary>_?On the contrary(?![a-z]),?_?,? ?)"
    r"|(?P<answer>_?I answer that(?![a-z]),?_?,? ?|I answer (?=with ))"
)
FOOTNOTE = re.compile(r"\s*\[\*((?:[^\[\]]|\[[^\[\]]*\])*)\]")


class SummaError(ValueError):
    """The text does not have the shape we expect."""


def clean(text: str) -> str:
    """Undo line wrapping and drop the marks for italics."""
    text = re.sub(r"\s+", " ", text).replace("_", "")
    return text.replace("--", "\u2014").strip()


def split_footnotes(text: str) -> tuple[str, list[dict]]:
    """Take the footnotes out of the text, keeping the words before each one."""
    footnotes = []
    plain = ""
    end = 0
    for match in FOOTNOTE.finditer(text):
        plain += text[end : match.start()]
        footnotes.append(
            {
                "after": " ".join(plain.replace("*", "").split()[-6:]),
                "text": match[1].strip(),
            }
        )
        end = match.end()
    return plain + text[end:], footnotes


class Reader:
    def __init__(self, part: str, short: str) -> None:
        self.part = part
        self.short = short
        self.question = 0
        self.question_title = ""
        self.article = 0
        self.article_title = ""
        self.passages: list[dict] = []
        self.paragraphs: list[str] | None = None

    def fail(self, message: str) -> None:
        raise SummaError(
            f"{self.short}, q. {self.question}, a. {self.article}: {message}"
        )

    def start(self, name: str, kind: str, label: str) -> None:
        """Begin a passage. Paragraphs are added to it until the next one."""
        where = [self.part]
        shown = f"ST {self.short}"
        if self.question:
            where.append(str(self.question))
            shown += f", q. {self.question}"
        if self.article:
            where.append(str(self.article))
            shown += f", a. {self.article}"
        self.paragraphs = []
        self.passages.append(
            {
                "locator": "/".join([*where, name]),
                "label": f"{shown}, {label}",
                "kind": kind,
                "section": {
                    "part": self.short,
                    "question": self.question or None,
                    "question_title": self.question_title or None,
                    "article": self.article or None,
                    "article_title": self.article_title or None,
                },
                "paragraphs": self.paragraphs,
            }
        )

    def title_notes(self, footnotes: list[dict]) -> None:
        """Keep the footnotes to a question's or article's title."""
        if footnotes:
            self.start("title", "editor-note", "title")
            for note in footnotes:
                note["text"] = clean(note["text"])
            self.passages[-1]["notes_only"] = footnotes

    def start_question(self, number: int, title: str) -> None:
        if number != self.question + 1:
            self.fail(f"question {number} is out of order")
        self.question, self.article, self.article_title = number, 0, ""
        title, footnotes = split_footnotes(title)
        title = re.sub(
            r"\(\s*(in )?[\w-]+ articles?\)", "", clean(title), flags=re.IGNORECASE
        )
        self.question_title = title.replace("*", "").strip()
        self.title_notes(footnotes)
        self.start("introduction", "introduction", "introduction")

    def start_article(self, ordinal: str | None, where: str | None) -> None:
        self.article += 1
        only = ordinal is None
        if (only and self.article != 1) or (
            not only and ordinal != ORDINALS[self.article - 1]
        ):
            self.fail(f"article heading {ordinal} is out of order")
        numbers = [int(n) for n in re.findall(r"\d+", where or "")]
        expected = [self.question] if only else [self.question, self.article]
        if numbers != expected:
            self.fail(f"heading says {where}")
        self.article_title = ""
        self.paragraphs = None

    def labeled(self, match: re.Match, text: str) -> None:
        """Begin the passage that a label such as "Obj. 2:" announces."""
        kinds = [p["kind"] for p in self.passages[self.first :]]
        if number := match["objection"]:
            if int(number) != kinds.count("objection") + 1 or len(kinds) + 1 != int(
                number
            ):
                self.fail(f"objection {number} is out of order")
            self.start(f"objection-{number}", "objection", f"objection {number}")
        elif number := match["reply"]:
            first = int(number.split()[0])
            before = [
                int(p["locator"].rsplit("-", 1)[1])
                for p in self.passages[self.first :]
                if p["kind"] == "reply"
            ]
            if "objection" not in kinds or (before and first <= before[-1]):
                self.fail(f"reply {number} is out of order")
            name = number.replace(" and ", "-")
            noun = "objections" if "and" in number else "objection"
            self.start(f"reply-{name}", "reply", f"reply to {noun} {number}")
        elif match["contrary"]:
            if "answer" in kinds or "on-the-contrary" in kinds:
                self.fail("a second 'on the contrary'")
            self.start("on-the-contrary", "on-the-contrary", "on the contrary")
        else:
            if "answer" in kinds:
                self.fail("a second answer")
            self.start("answer", "answer", "answer")
        self.paragraphs.append(text)

    def read(self, text: str) -> list[dict]:
        blocks = [b.strip() for b in re.split(r"\n\s*\n", text)]
        blocks = [b for b in blocks if b and not re.fullmatch(r"_{10,}", b)]
        position = 0
        while position < len(blocks):
            block = blocks[position]
            position += 1
            if block == "PROLOGUE":
                self.start("prologue", "introduction", "prologue")
            elif match := re.fullmatch(r"QUESTION (\d+)", block):
                self.start_question(int(match[1]), blocks[position])
                position += 1
            elif match := ARTICLE.fullmatch(block):
                self.start_article(match[1], match[2])
                title, notes = split_footnotes(blocks[position])
                position += 1
                if blocks[position].startswith("[*"):
                    notes += split_footnotes(blocks[position])[1]
                    position += 1
                self.article_title = clean(title).replace("*", "")
                self.title_notes(notes)
                self.first = len(self.passages)
            elif re.match(r"TREATISE ON |EVIL HABITS, ", block):
                self.paragraphs = None
            elif "(EDITORIAL NOTE)" in block:
                self.article, self.article_title = 0, ""
                self.start("editorial-note", "editor-note", "editorial note")
            elif self.article and (match := LABEL.match(block)):
                kinds = [p["kind"] for p in self.passages[self.first :]]
                if not match["objection"] and not match["reply"] and "answer" in kinds:
                    # The answer itself can go on with "On the contrary".
                    self.paragraphs.append(block)
                else:
                    keep = match["contrary"] or match["answer"]
                    self.labeled(match, block if keep else block[match.end() :])
            else:
                if self.paragraphs is None:
                    self.fail(f"text outside any passage: {block[:70]!r}")
                self.paragraphs.append(block)
        return self.passages


def finish(passages: list[dict]) -> list[dict]:
    """Join paragraphs, and turn footnotes into passages of their own."""
    result = []
    for passage in passages:
        paragraphs = passage.pop("paragraphs")
        text, footnotes = split_footnotes("\n".join(clean(p) for p in paragraphs))
        if "notes_only" in passage:
            footnotes = passage.pop("notes_only")
        else:
            text = text.replace("*", "").strip()
            result.append({**passage, "after": None, "text": text})
        for number, note in enumerate(footnotes, 1):
            result.append(
                {
                    **passage,
                    "locator": f"{passage['locator']}/note-{number}",
                    "label": f"Footnote {number} to {passage['label']}",
                    "kind": "editor-note",
                    **note,
                }
            )
    return result


def parse_summa(texts: dict[str, str], repairs: list[dict]) -> list[dict]:
    """Return the passages of all four parts, given each part's text by name.

    Repairs fix slips that hide where a passage starts, before the text is split.
    """
    passages = []
    for name, part, short in PARTS:
        text = texts[name]
        for repair in repairs:
            if repair["part"] == part:
                old = repair["old"]
                if text.count(old) != 1:
                    raise SummaError(f"{short}: repair not found once: {old[:60]!r}")
                text = text.replace(old, repair["new"])
        reader = Reader(part, short)
        passages += finish(reader.read(text))
        if reader.question != QUESTIONS[part]:
            raise SummaError(f"{short}: ends at question {reader.question}")
    return passages
