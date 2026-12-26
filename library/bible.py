"""Splits the Douay-Rheims Bible's source text into passages.

Scripture and the editor's words are kept apart: every passage says which it is.
"""

import re

# The source text's names for its books, with the names most readers know today.
BOOKS = {
    "Genesis": "Genesis",
    "Exodus": "Exodus",
    "Leviticus": "Leviticus",
    "Numbers": "Numbers",
    "Deuteronomy": "Deuteronomy",
    "Josue": "Joshua",
    "Judges": "Judges",
    "Ruth": "Ruth",
    "1 Kings": "1 Samuel",
    "2 Kings": "2 Samuel",
    "3 Kings": "1 Kings",
    "4 Kings": "2 Kings",
    "1 Paralipomenon": "1 Chronicles",
    "2 Paralipomenon": "2 Chronicles",
    "1 Esdras": "Ezra",
    "2 Esdras": "Nehemiah",
    "Tobias": "Tobit",
    "Judith": "Judith",
    "Esther": "Esther",
    "Job": "Job",
    "Psalms": "Psalms",
    "Proverbs": "Proverbs",
    "Ecclesiastes": "Ecclesiastes",
    "Canticle of Canticles": "Song of Songs",
    "Wisdom": "Wisdom",
    "Ecclesiasticus": "Sirach",
    "Isaias": "Isaiah",
    "Jeremias": "Jeremiah",
    "Lamentations": "Lamentations",
    "Baruch": "Baruch",
    "Ezechiel": "Ezekiel",
    "Daniel": "Daniel",
    "Osee": "Hosea",
    "Joel": "Joel",
    "Amos": "Amos",
    "Abdias": "Obadiah",
    "Jonas": "Jonah",
    "Micheas": "Micah",
    "Nahum": "Nahum",
    "Habacuc": "Habakkuk",
    "Sophonias": "Zephaniah",
    "Aggeus": "Haggai",
    "Zacharias": "Zechariah",
    "Malachias": "Malachi",
    "1 Machabees": "1 Maccabees",
    "2 Machabees": "2 Maccabees",
    "Matthew": "Matthew",
    "Mark": "Mark",
    "Luke": "Luke",
    "John": "John",
    "Acts": "Acts",
    "Romans": "Romans",
    "1 Corinthians": "1 Corinthians",
    "2 Corinthians": "2 Corinthians",
    "Galatians": "Galatians",
    "Ephesians": "Ephesians",
    "Philippians": "Philippians",
    "Colossians": "Colossians",
    "1 Thessalonians": "1 Thessalonians",
    "2 Thessalonians": "2 Thessalonians",
    "1 Timothy": "1 Timothy",
    "2 Timothy": "2 Timothy",
    "Titus": "Titus",
    "Philemon": "Philemon",
    "Hebrews": "Hebrews",
    "James": "James",
    "1 Peter": "1 Peter",
    "2 Peter": "2 Peter",
    "1 John": "1 John",
    "2 John": "2 John",
    "3 John": "3 John",
    "Jude": "Jude",
    "Apocalypse": "Revelation",
}
LABELS = {
    "title": "{book} {chapter}, title",
    "chapter-summary": "Editor's summary of {book} {chapter}",
    "introduction": "Editor's introduction to {book}",
    "prologue": "{book}, prologue",
}

TESTAMENTS = {
    "THE OLD TESTAMENT",
    "THE NEW TESTAMENT OF OUR LORD AND SAVIOUR JESUS CHRIST",
}
CHAPTER = re.compile(r"(\S.*) Chapter (\d+)")
VERSE = re.compile(r"(\d+)(a?):(\d+)\. ?(.+)")
# Headings the text prints between verses, such as "ALEPH." in Psalm 118.
HEADING = re.compile(r"[A-Z ]+\.?|Psalm 10 according to the Hebrews\.")
# Lines after a verse that are part of it.
VERSE_ENDINGS = ("The words of Job are ended.", "(Hitherto is related what was written")
# The digital copy numbers the end of Proverbs 12:11 as another 12:12.
END_OF_PROVERBS_12_11 = "He that is delighted in passing his time over wine"


def singular(book: str) -> str:
    return "Psalm" if book == "Psalms" else book


def slug(book: str) -> str:
    return book.lower().replace(" ", "-")


def modern_psalm(psalm: int, verse: int | None) -> str:
    """Convert the Vulgate's Psalm number to the one in most modern Bibles."""
    if psalm <= 8 or psalm >= 148:
        return str(psalm)
    if psalm == 9:
        return "9-10" if verse is None else "9" if verse <= 21 else "10"
    if psalm == 113:
        return "114-115" if verse is None else "114" if verse <= 8 else "115"
    if psalm in (114, 115):
        return "116"
    if psalm in (146, 147):
        return "147"
    return str(psalm + 1)


def verse_number(book: str, chapter: int, match: re.Match, last: int | None) -> int:
    number = int(match[3])
    if match[2]:  # Psalm 9 starts again at "9a:1" after verse 21.
        return number + 21
    if (book, chapter) == ("Psalms", 113) and last and last >= 8:
        return number + 8  # This Psalm starts again at 1 after verse 8.
    return number


def parse_bible(text: str) -> list[dict]:
    passages: list[dict] = []
    blocks = [" ".join(b.split()) for b in re.split(r"\n{2,}", text) if b.strip()]
    book = None  # None between a book's title and its first chapter
    chapter = None
    opening: list[str] = []  # Lines since the last chapter heading or book title
    heading = None
    last_verse = None

    def add(kind: str, locator: str, label: str, words: str, verse=None) -> None:
        nonlocal heading
        passages.append(
            {
                "locator": f"{slug(book)}/{locator}",
                "label": label,
                "kind": kind,
                "section": {
                    "book": book,
                    "modern_book": BOOKS[book],
                    "chapter": chapter,
                    "modern_psalm": modern_psalm(chapter, verse)
                    if book == "Psalms" and chapter
                    else None,
                },
                "heading": None if kind == "editor-note" else heading,
                "text": words,
            }
        )
        if kind != "editor-note":
            heading = None

    def add_named(kind: str, name: str, words: str) -> None:
        locator = f"{chapter}/{name}" if chapter else name
        name = singular(book) if chapter else book
        add(kind, locator, LABELS[kind].format(book=name, chapter=chapter), words)

    def add_note(words: str) -> None:
        target = next(p for p in reversed(passages) if p["kind"] != "editor-note")
        count = len(passages) - passages.index(target)
        name = "note" if count == 1 else f"note-{count}"
        locator = target["locator"].split("/", 1)[1]
        verse = int(locator.split("/")[1]) if target["kind"] == "verse" else None
        add(
            "editor-note",
            f"{locator}/{name}",
            f"Editor's note on {target['label']}",
            words,
            verse,
        )

    def add_book_opening() -> None:
        nonlocal heading
        heading, *rest = opening
        if "THE PROLOGUE." in rest:
            introduction, _, prologue = rest
            add_named("introduction", "introduction", introduction)
            add_named("prologue", "prologue", prologue)
        elif "PREFACE" in rest:
            introduction, _, preface, note = rest
            add_named("introduction", "introduction", introduction)
            add_named("prologue", "prologue", preface)
            add_note(note)
        elif rest:
            (introduction,) = rest
            add_named("introduction", "introduction", introduction)

    def add_chapter_opening() -> None:
        nonlocal heading
        lines = [line for line in opening if "...." not in line]
        notes = [line for line in opening if "...." in line]
        first_letter = lines.pop() if lines and lines[-1] == "ALEPH." else None
        title = None
        # Unnumbered words of the text itself, such as "Alleluia."
        if (book == "Psalms" and len(lines) == 3) or (book, chapter) == ("Baruch", 6):
            title = lines.pop()
        if lines:
            add_named("chapter-summary", "summary", " ".join(lines))
        if title:
            add_named("title", "title", title)
        for note in notes:
            add_note(note)
        heading = first_letter or heading

    for index, block in enumerate(blocks):
        found = CHAPTER.fullmatch(block)
        if found and found[1] in BOOKS:
            if found[1] != book:
                book, chapter = found[1], None
                add_book_opening()
            chapter, last_verse, opening = int(found[2]), None, []
            continue
        if (found := VERSE.fullmatch(block)) and book:
            if int(found[1]) != chapter:
                raise ValueError(f"{book} {chapter}: verse {found[1]}:{found[3]}")
            if last_verse is None:
                add_chapter_opening()
            words = found[4]
            if words.startswith(END_OF_PROVERBS_12_11):
                passages[-1]["text"] += f" {words}"
                continue
            last_verse = verse_number(book, chapter, found, last_verse)
            label = f"{singular(book)} {chapter}:{last_verse}"
            add("verse", f"{chapter}/{last_verse}", label, words, last_verse)
            continue
        if last_verse is None:
            if block not in TESTAMENTS:
                opening.append(block)
        elif block in TESTAMENTS or starts_book(blocks, index):
            book, last_verse = None, None
            opening = [] if block in TESTAMENTS else [block]
        elif HEADING.fullmatch(block):
            heading = block
        elif block.startswith(VERSE_ENDINGS):
            passages[-1]["text"] += f" {block}"
        else:
            add_note(block)
    for passage in passages:
        passage["label"] += " (Douay-Rheims)"
    return passages


def starts_book(blocks: list[str], index: int) -> bool:
    """Tell a book's title from a heading inside a book: Chapter 1 follows it."""
    if not re.fullmatch(r"[A-Z ,’.]+", blocks[index]):
        return False
    for block in blocks[index + 1 : index + 6]:
        if VERSE.fullmatch(block):
            return False
        if found := CHAPTER.fullmatch(block):
            return found[2] == "1"
    return False
