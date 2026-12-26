"""Finds the library passages that best fit a question.

Everything else should call search(). What is behind it can then be replaced.
Build the search file first: uv run --group rag python rag/build_index.py
"""

import json
import re
import sqlite3
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "build" / "library.db"
MODES = ("keyword", "meaning", "both", "judged")

# How many passages each kind of search hands on, and how much the order matters
# when the two lists are joined (reciprocal rank fusion, with its usual constant).
CANDIDATES = 100
MEANINGS = 2000
FUSION = 60
# Keywords count for less, because at equal weight they pushed better matches down.
# Chosen on the questions that are not held out.
WEIGHTS = {"keyword": 0.2, "meaning": 1}
# The council's own business, such as putting off a session, answers few questions.
BUSINESS = 0.5
NEIGHBORS = 2
# The Summa holds two thirds of the library's words, so without these it crowds out
# short answers. Each work gets some of the results, and more of those that are judged.
# One each, because two from each of six works left no place in the top ten for the best matches.
SHOWN_PER_WORK = 1
JUDGED_PER_WORK = 10
# Judging reads the start of a long passage only, to save time.
JUDGED_WORDS = 260
# Below this, a passage probably doesn't answer the question. Chosen on the questions
# that are not held out.
LIKELY = -2.2

# A repeated question with this many more words is shown as well. The other repeats differ
# by two words at most, and the one that says more has 23 more.
EXTRA_WORDS = 5

STOP_WORDS = set(
    "a about all am an and any are as at be been but by can could did do does for "
    "from had has have he her his how i if in is it its me my no not of on one or "
    "our she should so than that the their them then there they this to us was we "
    "were what when where which who whom why will with would you your".split()
)
BOOK_AND_PLACE = re.compile(
    r"\b((?:[1-4] )?[a-z]+(?: of [a-z]+)?) (\d+)(?::(\d+)(?:\s*[-–]\s*(\d+))?)?(?!\d)", re.I
)
CATECHISM_PLACE = re.compile(
    r"baltimore catechism(?:,? (?:no\.?|number)? ?(\d)\b)?.*?\bq(?:uestion|\.)?\s*(\d+)", re.I
)
SUMMA_PLACE = re.compile(
    r"\b(?:st|summa(?: theologi(?:ae|ca))?)[, ]+(I-II|II-II|III|I)[, ]+"
    r"q(?:uestion|\.)?\s*(\d+)[, ]+a(?:rticle|\.)?\s*(\d+)", re.I
)
TRENT_SESSION = re.compile(
    r"\bsess(?:ion|\.)?\s*(\d+|[IVX]+)\b|\b(\d+)(?:st|nd|rd|th)\s+session\b", re.I
)
TRENT_PART = re.compile(r"\b(canon|can\.|chapter|ch\.)\s*(\d+|[IVX]+)\b", re.I)
SUMMA_PARTS = {"I": "1", "I-II": "1-2", "II-II": "2-2", "III": "3"}


class Library:
    def __init__(self, index: Path = INDEX, embed=None, judge=None):
        """embed turns a question into numbers, and judge scores passages against it.
        Without them, the real models are loaded the first time a search needs them."""
        if not Path(index).exists():
            raise FileNotFoundError(f"{index} is missing. Build it with rag/build_index.py")
        self.db = sqlite3.connect(index)
        self.embed = embed
        self.judge = judge
        self.numbers = {}
        self.ids = []
        self.books = defaultdict(set)
        # No. 3 of the Baltimore Catechism repeats all of No. 2. These are its copies,
        # without any that say more than the original.
        self.copies = {}
        for number, passage_id, modern, old in self.db.execute(
            "SELECT number, id, modern_book, book FROM passages ORDER BY number"
        ):
            self.numbers[passage_id] = number
            self.ids.append(passage_id)
            if modern:
                slug = passage_id.split("/")[1]
                self.books[modern.lower()].add(slug)
                self.books[old.lower()].add(slug)
        for passage_id, original in self.db.execute(
            "SELECT id, data ->> 'also_in' FROM passages WHERE data ->> 'also_in' IS NOT NULL"
        ):
            if not self.says_more(passage_id, original):
                self.copies[passage_id] = original
        business = "SELECT id FROM passages WHERE data ->> 'about' = 'procedure'"
        self.business = {row[0] for row in self.db.execute(business)}
        rows = self.db.execute("SELECT passage, vector FROM vectors ORDER BY rowid").fetchall()
        self.owners = np.array([row[0] for row in rows], dtype=np.int64)
        self.vectors = np.frombuffer(b"".join(row[1] for row in rows), dtype="<f4")
        self.vectors = self.vectors.reshape(len(rows), -1) if rows else None

    def passage(self, passage_id: str) -> dict:
        row = self.db.execute("SELECT data FROM passages WHERE id = ?", (passage_id,)).fetchone()
        return json.loads(row[0])

    def says_more(self, copy: str, original: str) -> bool:
        """Whether a copy has at least a short sentence that the original lacks."""
        lengths = [len(self.passage(i)["answer"].split()) for i in (copy, original)]
        return lengths[0] - lengths[1] >= EXTRA_WORDS

    def by_keyword(self, question: str, limit: int = CANDIDATES) -> list[tuple[str, float]]:
        words = [w for w in re.findall(r"\w+", question.lower()) if w not in STOP_WORDS]
        if not words:
            return []
        # bm25 gives better matches lower numbers. A word in the title counts double.
        rows = self.db.execute(
            "SELECT rowid, -bm25(words, 2, 1) AS score FROM words WHERE words MATCH ? "
            "ORDER BY score DESC LIMIT ?",
            (" OR ".join(f'"{word}"' for word in words), limit),
        )
        return [(self.ids[number], score) for number, score in rows]

    def by_meaning(self, question: str, limit: int = CANDIDATES) -> list[tuple[str, float]]:
        if self.vectors is None:
            raise ValueError("This index was built without a model, so it only has keywords")
        if self.embed is None:
            from embed import MODELS, Model

            name = self.db.execute("SELECT value FROM about WHERE key = 'model'").fetchone()[0]
            self.embed = Model(MODELS[name]).question
        scores = self.vectors @ np.asarray(self.embed(question), dtype="<f4")
        best = {}
        for row in np.argsort(-scores)[: limit * 4]:
            best.setdefault(self.ids[self.owners[row]], float(scores[row]))
        return list(best.items())[:limit]

    def by_citation(self, question: str) -> list[str]:
        """The passages a question names, such as John 6:54, Psalm 23 or ST I, q. 2, a. 3."""
        found = []
        if match := CATECHISM_PLACE.search(question):
            passage_id = f"baltimore-{3 if match[1] == '3' else 2}/{match[2]}"
            if not match[1] and passage_id not in self.numbers:
                passage_id = f"baltimore-3/{match[2]}"  # No. 2 stops at 421.
            found.append(passage_id)
        for part, number, article in SUMMA_PLACE.findall(question):
            found.append(f"summa/{SUMMA_PARTS[part.upper()]}/{number}/{article}/answer")
        session, part = TRENT_SESSION.search(question), TRENT_PART.search(question)
        if session and part and re.search(r"\btrent\b", question, re.I):
            found += self.trent(question, session[1] or session[2], *part.groups())
        for name, chapter, first, last in BOOK_AND_PLACE.findall(question):
            name = {"psalm": "psalms"}.get(name.lower(), name.lower())
            for slug in sorted(self.books.get(name, ())):
                if not first:
                    found += self.chapter(slug, chapter)[:NEIGHBORS]
                    continue
                for verse in range(int(first), min(int(last or first), int(first) + 20) + 1):
                    found += self.verse(slug, chapter, verse)
        return [passage_id for passage_id in dict.fromkeys(found) if passage_id in self.numbers]

    def trent(self, question: str, session: str, kind: str, number: str) -> list[str]:
        """The canons or chapters with this number in one session of the Council of Trent.
        A session can have several decrees. One the question names wins, then doctrine."""
        kind = "canon" if kind.lower().startswith("can") else "chapter"
        rows = self.db.execute(
            "SELECT id, data ->> 'about' FROM passages WHERE id LIKE ? ORDER BY number",
            (f"trent/{arabic(session)}/%/{kind}-{arabic(number)}",),
        ).fetchall()
        named = [i for i, _ in rows if i.split("/")[2].replace("-", " ") in question.lower()]
        return named or [i for i, _ in sorted(rows, key=lambda row: row[1] != "doctrine")]

    def chapter(self, slug: str, chapter: str) -> list[str]:
        """A chapter's verses. Psalms go by their modern number, which people use today."""
        column = "modern_psalm" if slug == "psalms" else "chapter"
        rows = self.db.execute(
            f"SELECT id FROM passages WHERE id LIKE ? AND {column} = ? AND kind = 'verse' "
            "ORDER BY number",
            (f"douay-rheims/{slug}/%", chapter),
        )
        return [row[0] for row in rows]

    def verse(self, slug: str, chapter: str, verse: int) -> list[str]:
        return [i for i in self.chapter(slug, chapter) if i.endswith(f"/{verse}")]

    def related(self, passage_id: str) -> list[str]:
        """What must be read with a passage so that it is not misunderstood."""
        work, *place = passage_id.split("/")
        if work == "summa" and len(place) >= 4 and place[2].isdigit():
            article = "/".join([work, *place[:3]])
            wanted = [f"{article}/answer"]
            if place[3].startswith("objection-"):
                wanted.append(f"{article}/reply-{place[3].removeprefix('objection-')}")
            if len(place) > 4:  # A note: give the passage it belongs to.
                wanted.insert(0, passage_id.rsplit("/", 1)[0])
        elif work == "douay-rheims" and len(place) >= 3 and place[2].isdigit():
            chapter, verse = "/".join([work, *place[:2]]), int(place[2])
            around = range(verse - NEIGHBORS, verse + NEIGHBORS + 1)
            wanted = [f"{chapter}/{number}" for number in around]
        else:
            wanted = []
        return [i for i in dict.fromkeys(wanted) if i != passage_id and i in self.numbers]

    def result(self, passage_id: str) -> dict:
        """A passage with the ones that must be read with it.

        For any part of an article in the Summa, Aquinas's answer comes first and the
        part that was found comes with it, so an objection is never the result itself.
        """
        ids = [passage_id, *self.related(passage_id)]
        answer = f"{article_of(passage_id)}/answer"
        if answer in ids:
            ids.remove(answer)
            ids.insert(0, answer)
        return {"ids": ids, "found": passage_id}

    def distinct(self, ranked: list[str]) -> list[dict]:
        """The ranking without passages that a better result already shows."""
        results, shown, articles = [], set(), set()
        for passage_id in ranked:
            article = self.copies.get(passage_id) or article_of(passage_id)
            if passage_id in shown or article in articles:
                continue
            result = self.result(passage_id)
            shown.update(result["ids"])
            articles.add(article)
            results.append(result)
        return results

    def text_to_judge(self, ids: list[str]) -> str:
        first = self.passage(ids[0])
        if first.get("kind") == "verse":
            ids = sorted(ids, key=self.numbers.get)
            text = " ".join(self.passage(i)["text"] for i in ids)
        else:
            text = first.get("text") or f"{first['question']}\n{first['answer']}"
        title = self.db.execute(
            "SELECT title FROM words WHERE rowid = ?", (self.numbers[ids[0]],)
        ).fetchone()[0]
        return f"{title}\n{' '.join(text.split()[:JUDGED_WORDS])}"

    def search(self, question: str, limit: int = 10, mode: str = "both") -> list[dict]:
        """The best passages, each with the ones that must be read with it.

        match says why it was found: citation, keyword, meaning or both. Judged mode
        takes seconds. It adds fit, how well the passage answers the question, and likely,
        which is False when it probably doesn't. If no result is likely, the library may
        not cover the question. Other modes leave fit as None, and likely too unless the
        question names the passage.
        """
        if mode not in MODES:
            raise ValueError(f"mode must be one of {', '.join(MODES)}")
        if not question.strip():
            return []
        rankings = {}
        if mode != "meaning":
            rankings["keyword"] = self.by_keyword(question)
        if mode != "keyword":
            rankings["meaning"] = self.by_meaning(question, MEANINGS)
        points, match = defaultdict(float), defaultdict(set)
        for name, ranking in rankings.items():
            originals = [i for i, _ in ranking if i not in self.copies]
            for rank, passage_id in enumerate(originals, 1):
                weight = WEIGHTS[name] * (BUSINESS if passage_id in self.business else 1)
                points[passage_id] += weight / (FUSION + rank)
                match[passage_id].add(name)
        cited = self.by_citation(question)
        ranked = cited + [i for i in sorted(points, key=lambda i: -points[i]) if i not in cited]
        results = self.distinct(ranked)
        first = [r for r in results if r["found"] in cited]
        rest = [r for r in results if r["found"] not in cited]
        if mode == "judged":
            rest = first_of_each_work(rest, JUDGED_PER_WORK)
            if self.judge is None:
                from embed import Judge

                self.judge = Judge()
            fits = self.judge(question, [self.text_to_judge(r["ids"]) for r in rest])
            for result, fit in zip(rest, fits, strict=True):
                result["fit"] = fit
            rest.sort(key=lambda r: -r["fit"])
        elif mode == "both" and len(rest) > limit:
            kept = first_of_each_work(rest, SHOWN_PER_WORK)[:limit]
            others = [r for r in rest if r not in kept][: limit - len(kept)]
            rest = [r for r in rest if r in kept or r in others]

        complete = []
        for result in [*first, *rest][:limit]:
            found, fit = result["found"], result.get("fit")
            names = match[found]
            why = "citation" if found in cited else "both" if len(names) > 1 else min(names)
            passage, *related = [self.passage(i) for i in result["ids"]]
            complete.append(
                {
                    "passage": passage,
                    "related": related,
                    "match": why,
                    "fit": fit,
                    "likely": why == "citation" or (None if fit is None else fit > LIKELY),
                }
            )
        return complete


def arabic(number: str) -> int:
    """A number written as 13 or XIII."""
    if number.isdigit():
        return int(number)
    values = [{"I": 1, "V": 5, "X": 10}[letter] for letter in number.upper()]
    after = [*values[1:], 0]
    return sum(-v if v < a else v for v, a in zip(values, after, strict=True))


def article_of(passage_id: str) -> str:
    """The article of the Summa a passage belongs to, or the passage's own id."""
    work, *place = passage_id.split("/")
    if work == "summa" and len(place) >= 4 and place[2].isdigit():
        return "/".join([work, *place[:3]])
    return passage_id


def first_of_each_work(results: list[dict], count: int) -> list[dict]:
    """The first few results from each work, still in order."""
    taken, kept = defaultdict(int), []
    for result in results:
        work = result["found"].split("/")[0]
        taken[work] += 1
        if taken[work] <= count:
            kept.append(result)
    return kept


_library = None


def search(question: str, limit: int = 10, mode: str = "both") -> list[dict]:
    """Searches the default library file. See Library.search for what comes back."""
    global _library
    _library = _library or Library()
    return _library.search(question, limit, mode)
