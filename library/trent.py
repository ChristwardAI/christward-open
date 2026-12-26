"""Splits the web page with the canons and decrees of Trent into passages.

A passage is one canon, one chapter, or a whole decree that has no chapters. A
canon states a view in order to condemn it, so each passage says what it is.
"""

import html
import re

SESSIONS = [
    "FIRST", "SECOND", "THIRD", "FOURTH", "FIFTH", "SIXTH", "SEVENTH", "EIGHTH",
    "NINTH", "TENTH", "ELEVENTH", "TWELFTH", "THIRTEENTH", "FOURTEENTH", "FIFTEENTH",
    "SIXTEENTH", "SEVENTEENTH", "EIGHTEENTH", "NINETEENTH", "TWENTIETH",
    "TWENTY-FIRST", "TWENTY-SECOND", "TWENTY-THIRD", "TWENTY-FOURTH", "TWENTY-FIFTH",
]  # fmt: skip

NEXT = ("INDICTION OF THE NEXT SESSION", "next-session", "Indiction of the next Session", "procedure")
REFORM = ("DECREE ON REFORMATION", "reformation", "Decree on Reformation", "reform")
PROROGUE = (
    "DECREE FOR THE PROROGATION OF THE SESSION",
    "prorogation",
    "Decree for the prorogation of the Session",
    "procedure",
)
# Every heading of a decree in the order of the book: the words it starts with, the
# name used in locators, the name to show, and what the decree is about. The numbers
# are sessions. What comes before the first session or after the last is under 0 or 26.
DECREES = {
    0: [("THE BULL OF INDICTION", "bull-of-indiction", "Bull of Indiction, Paul III", "procedure")],
    1: [
        ("DECREE TOUCHING THE OPENING", "opening", "Decree touching the opening of the Council", "procedure"),
        NEXT,
    ],
    2: [
        ("DECREE TOUCHING THE MANNER OF LIVING", "manner-of-living", "Decree touching the manner of living during the Council", "procedure"),
        NEXT,
    ],
    3: [("DECREE TOUCHING THE SYMBOL", "symbol-of-faith", "Decree touching the Symbol of Faith", "doctrine"), NEXT],
    4: [
        ("DECREE CONCERNING THE CANONICAL", "canonical-scriptures", "Decree concerning the Canonical Scriptures", "doctrine"),
        ("DECREE CONCERNING THE EDITION", "sacred-books", "Decree concerning the edition, and the use, of the Sacred Books", "reform"),
        NEXT,
    ],
    5: [("DECREE CONCERNING ORIGINAL SIN", "original-sin", "Decree concerning Original Sin", "doctrine"), REFORM, NEXT],
    6: [
        ("DECREE ON JUSTIFICATION", "justification", "Decree on Justification", "doctrine"),
        ("ON JUSTIFICATION", "justification", "Canons on Justification", "doctrine"),
        REFORM,
        NEXT,
    ],
    7: [
        ("DECREE ON THE SACRAMENTS", "sacraments", "Decree on the Sacraments", "doctrine"),
        ("ON THE SACRAMENTS IN GENERAL", "sacraments", "Canons on the Sacraments in general", "doctrine"),
        ("ON BAPTISM", "baptism", "Canons on Baptism", "doctrine"),
        ("ON CONFIRMATION", "confirmation", "Canons on Confirmation", "doctrine"),
        REFORM,
        NEXT,
        ("BULL WITH FACULTY", "bull-of-transfer", "Bull with faculty to transfer the Council, Paul III", "procedure"),
    ],
    8: [("DECREE CONCERNING THE TRANSLATION", "translation", "Decree concerning the translation of the Council", "procedure")],
    9: [PROROGUE],
    10: [PROROGUE, ("BULL FOR THE RESUMPTION", "bull-of-resumption", "Bull for the resumption of the Council, Julius III", "procedure")],
    11: [("DECREE FOR RESUMING", "resumption", "Decree for resuming the Council", "procedure"), NEXT],
    12: [("DECREE", "decree", "Decree", "procedure")],
    13: [
        ("DECREE CONCERNING THE MOST HOLY", "eucharist", "Decree concerning the Most Holy Sacrament of the Eucharist", "doctrine"),
        ("ON THE MOST HOLY SACRAMENT", "eucharist", "Canons on the Most Holy Sacrament of the Eucharist", "doctrine"),
        REFORM,
        ("DECREE FOR POSTPONING", "postponement", "Decree for postponing the definition of four articles", "procedure"),
        ("SAFE-CONDUCT", "safe-conduct", "Safe-conduct granted to Protestants", "procedure"),
    ],
    14: [
        ("ON THE MOST HOLY SACRAMENTS OF PENANCE", None, "", ""),
        ("Doctrine on the Sacrament of Penance", "penance", "Doctrine on the Sacrament of Penance", "doctrine"),
        ("ON THE SACRAMENT OF EXTREME UNCTION", "extreme-unction", "Doctrine on the Sacrament of Extreme Unction", "doctrine"),
        ("ON THE MOST HOLY SACRAMENT OF PENANCE", "penance", "Canons on the Most Holy Sacrament of Penance", "doctrine"),
        ("ON THE SACRAMENT OF EXTREME UNCTION", "extreme-unction", "Canons on the Sacrament of Extreme Unction", "doctrine"),
        REFORM,
    ],
    15: [
        ("DECREE FOR PROROGUING", *PROROGUE[1:]),
        ("SAFE-CONDUCT", "safe-conduct", "Safe-conduct given to the Protestants", "procedure"),
    ],
    16: [
        ("DECREE FOR THE SUSPENSION", "suspension", "Decree for the suspension of the Council", "procedure"),
        ("BULL FOR THE CELEBRATION", "bull-of-celebration", "Bull for the celebration of the Council, Pius IV", "procedure"),
    ],
    17: [("DECREE FOR CELEBRATING", "celebration", "Decree for celebrating the Council", "procedure"), NEXT],
    18: [
        ("DECREE ON THE CHOICE OF BOOKS", "choice-of-books", "Decree on the choice of books", "procedure"),
        NEXT,
        ("SAFE-CONDUCT", "safe-conduct", "Safe-conduct granted to the German nation", "procedure"),
        ("EXTENSION THEREOF", "safe-conduct-extension", "Extension of the safe-conduct to other nations", "procedure"),
    ],
    19: [PROROGUE],
    20: [PROROGUE],
    21: [
        ("DECREE ON COMMUNION", "communion", "Doctrine on Communion under both species, and the Communion of infants", "doctrine"),
        ("ON COMMUNION UNDER BOTH", "communion", "Canons on Communion under both species, and the Communion of infants", "doctrine"),
        REFORM,
        NEXT,
    ],
    22: [
        ("DOCTRINE ON THE SACRIFICE", "mass", "Doctrine on the Sacrifice of the Mass", "doctrine"),
        ("ON THE SACRIFICE OF THE MASS", "mass", "Canons on the Sacrifice of the Mass", "doctrine"),
        ("DECREE CONCERNING THE THINGS", "celebration-of-mass", "Decree concerning the things to be observed, and to be avoided, in the celebration of Mass", "reform"),
        REFORM,
        ("DECREE TOUCHING THE PETITION", "chalice", "Decree touching the petition for the concession of the chalice", "reform"),
        NEXT,
    ],
    23: [
        ("THE TRUE AND CATHOLIC DOCTRINE", "order", "Doctrine on the Sacrament of Order", "doctrine"),
        ("ON THE SACRAMENT OF ORDER", "order", "Canons on the Sacrament of Order", "doctrine"),
        REFORM,
        NEXT,
    ],
    24: [
        ("DOCTRINE ON THE SACRAMENT", "matrimony", "Doctrine on the Sacrament of Matrimony", "doctrine"),
        ("ON THE SACRAMENT OF MATRIMONY", "matrimony", "Canons on the Sacrament of Matrimony", "doctrine"),
        ("DECREE ON THE REFORMATION OF MARRIAGE", "reformation-of-marriage", "Decree on the Reformation of Marriage", "reform"),
        REFORM,
        NEXT,
    ],
    25: [
        ("DECREE CONCERNING PURGATORY", "purgatory", "Decree concerning Purgatory", "doctrine"),
        ("ON THE INVOCATION", "saints-and-images", "On the invocation, veneration, and relics, of Saints, and on sacred images", "doctrine"),
        ("ON REGULARS AND NUNS", "regulars-and-nuns", "On Regulars and Nuns", "reform"),
        REFORM,
        ("DECREE FOR CONTINUING", "continuation", "Decree for continuing the Session on the following day", "procedure"),
        ("CONTINUATION OF THE SESSION", None, "", ""),
        ("DECREE CONCERNING INDULGENCES", "indulgences", "Decree concerning Indulgences", "doctrine"),
        ("ON CHOICE OF MEATS", "fasts", "On choice of meats; on fasts, and festival days", "reform"),
        ("ON THE INDEX OF BOOKS", "index-and-catechism", "On the Index of Books; on the Catechism, Breviary, and Missal", "reform"),
        ("ON THE PLACE OF AMBASSADORS", "ambassadors", "On the place of ambassadors", "procedure"),
        ("ON RECEIVING AND OBSERVING", "receiving-the-decrees", "On receiving and observing the decrees of the Council", "reform"),
        ("ON RECITING", "reciting-the-decrees", "On reciting the decrees of the Council under Paul III and Julius III", "procedure"),
        ("ON THE CLOSE OF THE COUNCIL", "close", "On the close of the Council", "procedure"),
        ("ACCLAMATIONS OF THE FATHERS", "acclamations", "Acclamations of the Fathers", "procedure"),
    ],
    26: [
        ("CONFIRMATION OF THE COUNCIL", "confirmation-of-the-council", "Confirmation of the Council", "procedure"),
        ("BULL OF OUR MOST HOLY LORD", "bull-of-confirmation", "Bull of confirmation, Pius IV", "procedure"),
    ],
}  # fmt: skip

SESSION = re.compile(r"SESSION THE ([A-Z-]+)\b")
CHAPTER = re.compile(r"CHAPTER ([IVXL]+)\.?\s*(.*)", re.DOTALL)
CANON = re.compile(r"CANON ([IVXL]+)\.[-\u2014]*\s*")
NUMBERED = re.compile(r"(\d)\. ")


class TrentError(ValueError):
    """The text does not have the shape we expect."""


def roman(numeral: str) -> int:
    values = [{"I": 1, "V": 5, "X": 10, "L": 50}[letter] for letter in numeral]
    pairs = zip(values, [*values[1:], 0], strict=True)
    return sum(-value if value < after else value for value, after in pairs)


def clean(text: str) -> str:
    """Undo line wrapping, drop spaces before marks and write every dash one way."""
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r" (?=[,;:?!.](?:\W|$))", "", text)
    text = re.sub(r" ?-{2,} ?|(?<=[,;:.)?!])-+ ?| -+(?=\w)", "\u2014", text)
    return text.strip()


def blocks_of(page: str) -> list[tuple[bool, str]]:
    """The page's paragraphs, each with whether it is centered like a heading."""
    page = re.sub(r"\s+", " ", page)
    # A page can start inside a word, with or without a hyphen before it.
    page = re.sub(r"(?<=[a-z])-? ?<B>\[Page \d+\]</B>(?=[a-z])", "", page)
    page = re.sub(r"(?<=[a-z])- <B>\[Page \d+\]</B> (?=[a-z])", "", page)
    page = re.sub(r"<B>\[Page \d+\]</B>", " ", page)
    page = re.sub(r"<P>|</?CENTER>", lambda m: f"\n{m[0]}\n", page, flags=re.I)
    page = re.sub(r"<BR>", "\0", page, flags=re.I)
    result = []
    centered = False
    for line in page.split("\n"):
        tag = line.strip().upper()
        if tag in ("<P>", "<CENTER>", "</CENTER>"):
            centered = {"<CENTER>": True, "</CENTER>": False}.get(tag, centered)
            continue
        text = html.unescape(re.sub(r"<[^>]+>", "", line))
        lines = [clean(part) for part in text.split("\0")]
        if text := "\n".join(part for part in lines if part):
            result.append((centered, text))
    return result


class Reader:
    def __init__(self) -> None:
        self.session = 0
        self.held: str | None = None
        self.waiting = list(DECREES[0])
        self.decree: tuple | None = None
        self.passages: list[dict] = []
        self.paragraphs: list[str] | None = None

    def fail(self, message: str) -> None:
        raise TrentError(f"session {self.session}: {message}")

    def start(self, name: str, kind: str, label: str, title: str | None = None) -> None:
        _, slug, decree, about = self.decree
        numbered = 0 < self.session < 26
        session = self.session if numbered else None
        where = [str(self.session), slug] if numbered else [slug]
        shown = ["Council of Trent", *([f"Session {session}"] if numbered else []), decree]
        self.paragraphs = []
        self.passages.append(
            {
                "locator": "/".join([*where, *([name] if name else [])]),
                "label": ", ".join([*shown, *([label] if label else [])]),
                "kind": kind,
                "about": about,
                "section": {
                    "session": session,
                    "held": self.held if numbered else None,
                    "decree": decree,
                    "title": title,
                },
                "paragraphs": self.paragraphs,
            }
        )

    def numbers(self, kind: str) -> int:
        """How many canons or chapters the current decree has so far."""
        found = 0
        for passage in reversed(self.passages):
            if passage["section"]["decree"] != self.decree[2]:
                break
            found += passage["kind"] == kind
        return found

    def start_session(self, ordinal: str) -> None:
        if self.waiting:
            self.fail(f"heading not found: {self.waiting[0][0]}")
        self.session += 1
        if ordinal != SESSIONS[self.session - 1]:
            self.fail(f"heading says {ordinal}")
        self.waiting = list(DECREES[self.session])
        self.held, self.decree, self.paragraphs = None, None, None

    def start_decree(self) -> None:
        self.decree = self.waiting.pop(0)
        self.paragraphs = None

    def text(self, text: str) -> None:
        """Add a paragraph, beginning a passage if it starts one."""
        if self.decree is None or self.decree[1] is None:
            if self.held is None and self.session:
                self.held = text
                return
            if self.session != 12:
                self.held = f"{self.held} {text}"
                return
            self.start_decree()  # The twelfth session has no heading for its decree.
        if match := CANON.match(text):
            number = roman(match[1])
            if number != self.numbers("canon") + 1:
                self.fail(f"canon {number} is out of order")
            self.start(f"canon-{number}", "canon", f"canon {number}")
            text = text[match.end() :]
        elif self.decree[1] == "original-sin" and (match := NUMBERED.match(text)):
            if int(match[1]) != self.numbers("canon") + 1:
                self.fail(f"number {match[1]} is out of order")
            self.start(f"canon-{match[1]}", "canon", f"canon {match[1]}")
            text = text[match.end() :]
        elif self.paragraphs is None:
            self.start("", "decree", "")
        elif self.passages[-1]["kind"] == "canon":
            self.start("closing", "decree", "closing words")
        self.paragraphs.append(text)

    def read(self, page: str) -> list[dict]:
        blocks = blocks_of(page)
        position = 0
        while position < len(blocks):
            centered, text = blocks[position]
            position += 1
            flat = text.replace("\n", " ")
            if match := SESSION.match(flat):
                self.start_session(match[1])
            elif match := CHAPTER.fullmatch(flat):
                title = match[2]
                if not title:
                    title = blocks[position][1].replace("\n", " ")
                    position += 1
                number = roman(match[1])
                if number != self.numbers("chapter") + 1:
                    self.fail(f"chapter {number} is out of order")
                self.start(f"chapter-{number}", "chapter", f"chapter {number}", title)
            elif flat in ("CONFIRMATION OF THE COUNCIL.",):
                if self.waiting:
                    self.fail(f"heading not found: {self.waiting[0][0]}")
                self.session, self.waiting = 26, list(DECREES[26])
                self.start_decree()
            elif self.waiting and flat.startswith(self.waiting[0][0]) and flat != "DECREE":
                self.start_decree()
            elif flat in ("Proem.",):
                self.paragraphs = None
            elif centered and flat.isupper():
                self.fail(f"unknown heading: {flat[:70]!r}")
            else:
                self.text(text)
        if self.session != 26 or self.waiting:
            self.fail("the text ends too early")
        return self.passages


def parse_trent(page: str, repairs: list[dict]) -> list[dict]:
    """Return the passages of the web page, after putting its slips right."""
    page = page[page.index("<B>[Page 1]</B>") : page.index("<a href=\"/texts/trent.html\">")]
    for repair in repairs:
        if page.count(repair["old"]) != 1:
            raise TrentError(f"repair not found once: {repair['old'][:60]!r}")
        page = page.replace(repair["old"], repair["new"])
    passages = Reader().read(page)
    divided = {p["locator"].rsplit("/", 1)[0] for p in passages if p["kind"] != "decree"}
    for passage in passages:
        # The words before a decree's first canon or chapter.
        if passage["kind"] == "decree" and passage["locator"] in divided:
            passage["locator"] += "/introduction"
            passage["label"] += ", introduction"
            passage["kind"] = "introduction"
        passage["text"] = "\n".join(passage.pop("paragraphs"))
        if not passage["text"]:
            raise TrentError(f"{passage['locator']}: no text")
    return passages
