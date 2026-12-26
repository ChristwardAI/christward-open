"""Splits our transcription of the 1923 Catechism of the Council of Trent into passages.

A passage is the text under one heading. The transcription marks headings with "#",
the words of a Commandment or Petition with ">", printed pages with "{14}" and
footnotes with "[^14-7]", which is note 7 on page 14.
"""

import re

NAME = "Catechism of the Council of Trent"
# The chapters in the order of the book, and the names their passages go by.
CHAPTERS = [
    ("Introductory", "introduction"),
    ("Part I: The Creed", "creed/introduction"),
    *((f"Article {n}: ", f"creed/article-{i}") for i, n in enumerate(
        ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"], 1
    )),
    ("Part II: The Sacraments", "sacraments/introduction"),
    ("The Sacrament of Baptism", "sacraments/baptism"),
    ("The Sacrament of Confirmation", "sacraments/confirmation"),
    ("The Sacrament of the Eucharist", "sacraments/eucharist"),
    ("The Sacrament of Penance", "sacraments/penance"),
    ("The Sacrament of Extreme Unction", "sacraments/extreme-unction"),
    ("The Sacrament of Holy Orders", "sacraments/holy-orders"),
    ("The Sacrament of Matrimony", "sacraments/matrimony"),
    ("Part III: The Decalogue", "decalogue/introduction"),
    *((f"The {name} Commandment", f"decalogue/commandment-{i}") for i, name in enumerate(
        ["First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth"], 1
    )),
    ("The Ninth and Tenth Commandments", "decalogue/commandments-9-and-10"),
    ("Prayer", "prayer/introduction"),
    ("Opening Words of the Lord’s Prayer", "prayer/opening-words"),
    *((f"The {name} Petition of the Lord’s Prayer", f"prayer/petition-{i}") for i, name in enumerate(
        ["First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh"], 1
    )),
    ("The Seal of the Lord’s Prayer", "prayer/seal"),
]  # fmt: skip

BLANK = {356, 476}  # Pages with nothing on them.

HEADING = re.compile(r"(#{1,4}) (.+)")
MARK = re.compile(r"\[\^(\d+)-(\w+)\]")
FOOTNOTE = re.compile(r"\[\^(\d+)-(\w+)\]: (.+)")
PAGE = re.compile(r"\{(\d+)\} ?")


class RomanCatechismError(ValueError):
    """The transcription is not in the shape we expect."""


class Reader:
    def __init__(self) -> None:
        self.passages: list[dict] = []
        self.headings: dict[int, str] = {}
        self.chapters = list(CHAPTERS)
        self.slug = ""
        self.page = 0
        self.epigraph: list[str] = []
        self.marks: list[tuple[str, str]] = []  # On a heading, before its text starts.
        self.current: dict | None = None

    def heading(self, level: int, title: str) -> None:
        self.marks += MARK.findall(title)
        title = MARK.sub("", title)
        self.headings = {k: v for k, v in self.headings.items() if k < level}
        self.headings[level] = title
        self.current = None
        if level > 2 or title == "Part IV: The Lord’s Prayer":
            return
        if not self.chapters or not title.startswith(self.chapters[0][0]):
            raise RomanCatechismError(f"unexpected chapter: {title!r}")
        self.slug = self.chapters.pop(0)[1]

    def start(self, page: int) -> None:
        part, chapter = self.headings.get(1), self.headings.get(2)
        headings = [self.headings[k] for k in (3, 4) if k in self.headings]
        number = 1 + sum(p["locator"].rsplit("/", 1)[0] == self.slug for p in self.passages)
        # "Part I: The Creed" is "Part I" in the label, and "Article I: ..." is "Article I".
        where = [NAME, part.split(":")[0]]
        if chapter:
            where.append(chapter.split(":")[0])
        self.current = {
            "locator": f"{self.slug}/{number}",
            "label": f"{', '.join([*where, ': '.join(h.rstrip(':') for h in headings)])} (page {page})",
            "section": {
                "part": part,
                "chapter": chapter,
                "headings": headings,
                "pages": [page, page],
            },
            "paragraphs": self.epigraph,
            "marks": self.marks,
        }
        self.epigraph, self.marks = [], []
        self.passages.append(self.current)

    def paragraph(self, text: str) -> None:
        pages = [int(number) for number in PAGE.findall(text)]
        first = self.page
        for number in pages:
            if number != self.page + (2 if self.page + 1 in BLANK else 1):
                raise RomanCatechismError(f"page {number} comes after page {self.page}")
            self.page = number
        if PAGE.match(text):
            first = pages[0]
        if text.startswith("> "):
            self.marks += MARK.findall(text)
            self.epigraph.append(MARK.sub("", PAGE.sub("", text[2:])))
            return
        if self.current is None:
            self.start(first)
        self.current["marks"] += MARK.findall(text)
        self.current["paragraphs"].append(MARK.sub("", PAGE.sub("", text)))
        self.current["section"]["pages"][1] = self.page


def parse_roman_catechism(source: str) -> list[dict]:
    reader = Reader()
    footnotes: dict[tuple[str, str], str] = {}
    for line in source.splitlines():
        if match := FOOTNOTE.fullmatch(line):
            key = match[1], match[2]
            if key in footnotes:
                raise RomanCatechismError(f"footnote {key} appears twice")
            footnotes[key] = match[3]
        elif match := HEADING.fullmatch(line):
            reader.heading(len(match[1]), match[2])
        elif line:
            reader.paragraph(line)
    if reader.chapters:
        raise RomanCatechismError(f"chapter not found: {reader.chapters[0][0]}")
    unused = set(footnotes)
    for passage in reader.passages:
        marks = passage.pop("marks")
        if missing := [mark for mark in marks if mark not in footnotes]:
            raise RomanCatechismError(f"{passage['locator']}: no footnote for {missing}")
        unused -= set(marks)
        passage["text"] = "\n".join(passage.pop("paragraphs"))
        passage["footnotes"] = [
            {"mark": mark, "page": int(page), "text": footnotes[page, mark]}
            for page, mark in dict.fromkeys(marks)
        ]
    if unused:
        raise RomanCatechismError(f"footnotes without a mark: {sorted(unused)}")
    return reader.passages
