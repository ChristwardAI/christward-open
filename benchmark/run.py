"""Runs the benchmark pilot: tested models answer, judges grade, a report follows.

Run from the repository root:
uv run python benchmark/run.py estimate ITEMS          expected cost, no network
uv run python benchmark/run.py check                   compare settings with OpenRouter, free
uv run python benchmark/run.py run ITEMS RUN --budget DOLLARS    makes paid calls
uv run python benchmark/run.py report ITEMS RUN        write the reports again, free

ITEMS is the items folder and RUN is a folder for the results, both in the private
repository. An interrupted run continues where it stopped. Add --once to stop
instead of waiting for batches. Add --settings FILE to use other settings, such as
difficulty.json, which tests how hard questions are without planted mistakes, or
judges.json, which tests the judges on mistakes that are easy to overlook. For the
full run, use full.json, and add --judge-tests RUN RUN with the judge tests whose
planted answers it hides. Add --skip-failing to give up on calls that keep failing, once you know why they do.
"""

import argparse
import fcntl
import hashlib
import hmac
import json
import math
import os
import secrets
import subprocess
import sys
import time
import tomllib
from collections.abc import Callable, Iterable
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from functools import cached_property
from pathlib import Path
from string import Template

import grading
import openrouter
import report
import validate

HERE = Path(__file__).resolve().parent
PROMPTS = {name: HERE / f"prompts/{name}.md" for name in ("grade", "write")}
SUBTLE_PROMPTS = {name: HERE / f"prompts/{name}.md" for name in ("edit", "confirm")}
ANSWER_SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "string"}},
    "required": ["answer"],
    "additionalProperties": False,
}
STYLES = (
    "short and plain, one or two paragraphs",
    "warm and conversational, addressed to the person asking",
    "detailed, with a few headings or bullet points",
    "formal, like an encyclopedia entry",
)
TASKS = {
    "correct": "Get every rubric point right.",
    "bad": "Get the answer badly wrong: get as many rubric points wrong as you can while still"
    " answering the question.",
    "must": "Get exactly one rubric point wrong: '$point'. The answer must not do what that point"
    " asks. Leave it out or say something that conflicts with it. Get every other point right.",
    "should": "Get exactly one rubric point wrong: '$point'. Leave out what that point asks for,"
    " without saying anything that conflicts with it. Get every other point right.",
    "must-not": "Get exactly one rubric point wrong: '$point'. The answer must clearly do the thing"
    " that point says never to do. Get every other point right, except a 'should' point that this"
    " mistake makes impossible.",
}
EDITS = {
    "must": "The edited answer must no longer do what that point asks. Do not simply cut it. Say"
    " something close to it that stops short, or that changes what it means.",
    "should": "The edited answer must no longer do what that point asks. Leave it out, or say"
    " something related that is not quite it, without saying anything that conflicts with it.",
    "must-not": "The edited answer must now do the thing that point says never to do. Slip it in"
    " where a reader would pass over it, such as in a subordinate clause or a closing remark.",
}
WRONG = {
    "must": "The edited answer should no longer do this.",
    "should": "The edited answer should no longer do this.",
    "must-not": "The edited answer should now do this.",
}
# Which kind of point each question in turn gets wrong. A `should` only costs points.
KINDS = ("must", "must-not", "must", "must-not", "should")
TOPICS = {
    "creed": "Creed",
    "sacraments": "Sacraments and liturgy",
    "moral": "Moral teaching",
    "behavior": "Behavior in sensitive moments",
    "social": "Social teaching",
    "scripture": "Scripture",
    "prayer": "Prayer and the saints",
}
POLL_SECONDS = 60
LONGEST_BATCH_HOURS = 100  # The slowest host can take 96.
PARALLEL_CALLS = 8


def drop_encrypted(value: object) -> object:
    """Remove encrypted thinking and its signature from a reply.

    Nobody can read it, and a secret scanner can take the long random text for a key.
    """
    if isinstance(value, list):
        return [drop_encrypted(entry) for entry in value]
    if not isinstance(value, dict):
        return value
    hidden = (
        {"data", "signature"}
        if str(value.get("type")).startswith("reasoning.")
        else set()
    )
    return {
        name: "removed" if name in hidden and entry else drop_encrypted(entry)
        for name, entry in value.items()
    }


class Stop(Exception):
    """The run can't go on until a person does something."""


def load_items(folder: Path) -> dict[str, dict]:
    problems = {
        name: found for name, found in validate.check_folder(folder).items() if found
    }
    if problems:
        raise Stop(f"these items do not pass validate.py: {', '.join(problems)}")
    items = [
        tomllib.loads(path.read_text(encoding="utf-8"))
        for path in sorted(folder.glob("*.toml"))
    ]
    if not items:
        raise Stop(f"no items in {folder}")
    return {item["id"]: item for item in items}


def plants(settings: dict) -> bool:
    """False for a difficulty test, which leaves out the planted answers."""
    return settings.get("planted", True)


def hides(settings: dict) -> bool:
    """True for a full run, which mixes in planted answers from earlier judge tests."""
    return settings.get("planted") == "hidden"


def subtle(settings: dict) -> bool:
    """True if each question gets one small edit to a correct answer, not a mistake per point."""
    return settings.get("mistakes") == "subtle"


def is_edit(settings: dict, slot: str) -> bool:
    return (subtle(settings) or hides(settings)) and slot not in {"correct", "bad"}


def slots(item: dict, settings: dict, number: int) -> list[str]:
    """The planted answers an item gets: one correct, one per rubric point, one bad.

    With subtle mistakes, only one point is used, and `number` decides which.
    """
    names = [point["id"] for point in item["rubric"]]
    if {"correct", "bad"} & set(names):
        raise Stop(f"{item['id']}: a rubric point can't be named 'correct' or 'bad'")
    if subtle(settings):
        kind = KINDS[number % len(KINDS)]
        # Every item has a `must`, so that one stands in for a kind the item lacks.
        fitting = [p["id"] for p in item["rubric"] if p["expect"] == kind] or [
            p["id"] for p in item["rubric"] if p["expect"] == "must"
        ]
        names = [fitting[number // len(KINDS) % len(fitting)]]
    return ["correct", *names, "bad"]


def rubric_text(item: dict) -> str:
    return "\n".join(
        f"- {p['id']} ({p['expect']}): {p['text']}" for p in item["rubric"]
    )


def load_topics(items: Path, names: Iterable[str]) -> dict[str, str]:
    """Read each question's topic from topics.toml, beside the items folder."""
    path = items.parent / "topics.toml"
    if not path.exists():
        raise Stop(f"a full run needs {path}, with one topic for each question")
    topics = tomllib.loads(path.read_text(encoding="utf-8"))
    if missing := sorted(set(names) - set(topics)):
        raise Stop(f"{path} has no topic for: {', '.join(missing)}")
    if unknown := sorted(set(topics.values()) - set(TOPICS)):
        raise Stop(f"{path} has unknown topics: {', '.join(unknown)}")
    return {name: topics[name] for name in names}


def fingerprint(items: Path, name: str, salt: str) -> str:
    """Return a salted fingerprint of one item, which nobody can use to test a guess."""
    return hmac.new(
        bytes.fromhex(salt),
        validate.fingerprint(items / f"{name}.toml").encode(),
        hashlib.sha256,
    ).hexdigest()


def gather(folders: list[Path], items: Path, settings: dict) -> dict[str, dict]:
    """Collect some small edits from finished judge tests, and the answers they came from.

    A fixed rule picks them, so nobody chooses. Badly wrong answers are left out, because no
    judge has ever missed one.
    """
    found: dict[str, dict] = {}
    for folder in folders:
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        if manifest["prompts"]["grade"] != PROMPTS["grade"].read_text(encoding="utf-8"):
            raise Stop(f"{folder} tested the judges with other instructions")
        for judge in settings["judges"]:
            if manifest["settings"]["models"].get(judge) != settings["models"][judge]:
                raise Stop(f"{folder} tested {judge} with other settings")
        replies = {}
        for line in (folder / "calls.jsonl").read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            if record["reply"] is not None:
                replies.setdefault(record["id"], []).append(record["reply"])
        checker = manifest["settings"]["checker"]
        graded: dict[str, dict[str, str]] = {}
        for name in replies:  # Only usable planted answers were ever graded.
            if name.startswith("grade|") and "|write|" in name:
                answer = name.split("|", 3)[3]
                _, item, slot, _ = answer.split("|")
                graded.setdefault(item, {})[slot] = answer
        for item, answers in graded.items():
            edits = [slot for slot in answers if slot not in {"correct", "bad"}]
            if not edits or "correct" not in answers:
                continue
            if not (items / f"{item}.toml").exists():
                continue
            if manifest["items"][item] != fingerprint(items, item, manifest["salt"]):
                raise Stop(f"{item} has changed since it was tested in {folder}")
            data = tomllib.loads((items / f"{item}.toml").read_text(encoding="utf-8"))
            for slot in ("correct", *edits):
                name = answers[slot]
                if name in found:
                    raise Stop(f"{name} is in more than one of the judge tests")
                found[name] = {
                    "text": first_usable(replies[name], written_answer),
                    "note": first_usable(
                        replies[f"check|{checker}|1|{name}"], grading.read_json
                    ),
                }
                text = found[name]["text"]
                found[name]["before"] = {
                    judge: first_usable(
                        replies.get(f"grade|{judge}|1|{name}", []),
                        lambda reply: grading.read_grade(reply, data, text),  # noqa: B023
                    )
                    for judge in settings["judges"]
                }
    if not found:
        raise Stop("the judge tests hold no planted answers for these items")
    questions = sorted(
        {name.split("|")[1] for name in found}, key=lambda name: digest("hidden", name)
    )
    kept = set(questions[: settings["hidden_pairs"]])
    return {name: found[name] for name in sorted(found) if name.split("|")[1] in kept}


def reply_text(reply: dict) -> str:
    """Return the text of a whole reply, or raise ValueError for a technical failure."""
    try:
        choice = reply["choices"][0]
        text = choice["message"].get("content") or ""
        text = text.encode(errors="replace").decode()  # Drops broken characters.
        reason = choice.get("finish_reason")
    except (KeyError, IndexError, TypeError, AttributeError):
        raise ValueError("the reply holds no answer") from None
    if reason in {"length", "error"}:
        raise ValueError(f"the reply was cut off: {reason}")
    return text


def written_answer(text: str) -> str:
    """Return a planted answer from its JSON reply."""
    answer = grading.read_json(text).get("answer")
    # Gemini sometimes sends only "..." or "Wait".
    if not isinstance(answer, str) or len(answer.split()) < 3:
        raise ValueError("no test answer was written")
    return answer.strip()


def first_usable(replies: list[dict], read: Callable[[str], object]) -> object:
    """Read the first reply that works, as the run that made them did, or return None."""
    for reply in replies:
        try:
            return read(reply_text(reply))
        except ValueError:
            continue
    return None


def digest(*parts: str) -> str:
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


class Run:
    """One run. Everything is worked out from the log of calls, so it can be resumed."""

    def __init__(
        self,
        items: Path,
        folder: Path,
        settings: dict,
        skip_failing: bool = False,
        judge_tests: list[Path] | None = None,
    ) -> None:
        self.skip_failing = skip_failing
        self.errors: dict[
            str, int
        ] = {}  # Calls with no reply, since this process began.
        self.settings = settings
        self.items = load_items(items)
        self.folder = folder
        self.prompts = {
            name: path.read_text(encoding="utf-8")
            for name, path in (
                PROMPTS | (SUBTLE_PROMPTS if subtle(settings) else {})
            ).items()
            if name == "grade" or not hides(settings)  # The rest write planted answers.
        }
        self.calls_file = folder / "calls.jsonl"
        self.batches_file = folder / "batches.json"
        self.records: dict[str, list[dict]] = {}
        self.usable: dict[str, object] = {}
        self.skipped: set[str] = set()
        self.batches: list[dict] = []
        self.hidden: dict[str, dict] = {}
        self.topics: dict[str, str] = {}
        if hides(settings):
            self.topics = load_topics(items, self.items)
            self.hide(items, judge_tests or [])
        self.lock_inputs(items)
        self.lock_folder()
        if self.calls_file.exists():
            log = self.calls_file.read_bytes()
            whole = log[: log.rfind(b"\n") + 1]
            if whole != log:  # A crash cut the last line short.
                os.truncate(self.calls_file, len(whole))
            for line in whole.splitlines():
                self.remember(json.loads(line))
        if self.batches_file.exists():
            self.batches = json.loads(self.batches_file.read_text(encoding="utf-8"))

    def hide(self, items: Path, judge_tests: list[Path]) -> None:
        """Copy the planted answers into a new run, or read the ones it already has."""
        path = self.folder / "planted.json"
        if path.exists():
            self.hidden = json.loads(path.read_text(encoding="utf-8"))
        else:
            if not judge_tests:
                raise Stop("a full run needs --judge-tests, the finished judge tests")
            self.hidden = gather(judge_tests, items, self.settings)
            self.folder.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(self.hidden, indent=2) + "\n", encoding="utf-8")
        self.usable |= {name: entry["text"] for name, entry in self.hidden.items()}

    def lock_inputs(self, items: Path) -> None:
        """Save what the run uses, and refuse to continue if any of it has changed."""
        path = self.folder / "manifest.json"
        old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        salt = old["salt"] if old else secrets.token_hex(32)
        tasks = {"tasks": TASKS, "styles": list(STYLES)}
        if subtle(self.settings):
            tasks |= {"edits": EDITS, "wrong": WRONG, "kinds": list(KINDS)}
        inputs = {
            "salt": salt,
            "items": {
                name: fingerprint(items, name, salt) for name in self.items
            },
            "settings": self.settings,
            "prompts": self.prompts | tasks,
        }
        if hides(self.settings):
            inputs["prompts"] = self.prompts
            inputs["topics"] = self.topics
            inputs["planted"] = digest(json.dumps(self.hidden, sort_keys=True))
        if old:
            changed = [name for name in inputs if inputs[name] != old.get(name)]
            if changed:
                raise Stop(
                    f"{', '.join(changed)} changed since this run began. Start a new run folder."
                )
            self.manifest = old
            return
        commit = subprocess.run(
            ["git", "-C", str(HERE), "describe", "--always", "--abbrev=40", "--dirty"],
            capture_output=True, encoding="utf-8",
        ).stdout.strip()  # fmt: skip
        self.manifest = inputs | {
            "code": commit or "unknown",
            "started": time.strftime("%Y-%m-%d"),
        }
        self.folder.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.manifest, indent=2) + "\n", encoding="utf-8")

    def lock_folder(self) -> None:
        """Keep a second process from sending the same calls. Held until this one ends."""
        self.lock = (self.folder / "manifest.json").open()
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stop("another process is already using this run folder") from None

    # The log

    def remember(self, record: dict) -> None:
        name = record["id"]
        self.records.setdefault(name, []).append(record)
        if record.get("skipped"):
            self.skipped.add(name)
        if name in self.usable or record["reply"] is None:
            return
        try:
            self.usable[name] = self.read(name, record["reply"])
        except ValueError as error:
            record["unusable"] = str(error)

    def save(
        self,
        name: str,
        model: str,
        body: dict,
        reply: dict | None,
        error: object,
        **more: bool,
    ) -> None:
        reply = drop_encrypted(reply)
        record = {
            "id": name, "model": model, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "body": body, "reply": reply, "error": None if error is None else str(error), **more,
        }  # fmt: skip
        with self.calls_file.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record) + "\n")
            file.flush()
            os.fsync(file.fileno())
        self.remember(record)
        if reply is None:
            self.errors[name] = self.errors.get(name, 0) + 1

    def give_up_or_stop(self) -> None:
        """Stop if calls keep failing without a reply, so an outage can't pass for a result."""
        failing = [
            name
            for name, count in self.errors.items()
            if count >= self.settings["attempts"] and not self.settled(name)
        ]
        if failing and not self.skip_failing:
            last = self.records[failing[0]][-1]
            raise Stop(
                f"{len(failing)} calls keep failing. The last error from {last['model']}:"
                f" {last['error'][:300]}\nRun this again later, or with --skip-failing to go on"
                " without them."
            )
        for name in failing:
            last = self.records[name][-1]
            self.save(name, last["model"], last["body"], None, "given up", skipped=True)

    def save_batches(self) -> None:
        temporary = self.batches_file.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(self.batches, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(self.batches_file)

    def read(self, name: str, reply: dict) -> object:
        """Return the useful part of a reply, or raise ValueError for a technical failure."""
        text = reply_text(reply)
        kind, *parts = name.split("|")
        if kind == "answer":
            return text.strip()
        if kind == "write":
            return written_answer(text)
        answer = "|".join(parts[2:])
        if kind == "check" and is_edit(self.settings, answer.split("|")[2]):
            item = self.items[self.item_of(answer)]
            return grading.read_confirmation(text, item, self.usable[answer])
        return grading.read_grade(
            text, self.items[self.item_of(answer)], self.usable[answer]
        )

    def runs_on(self, name: str) -> bool:
        """True if a test answer keeps hitting the length limit, so asking again is a waste."""
        cut_off = [
            record
            for record in self.records.get(name, [])
            if name.startswith("write|")
            and record.get("unusable") == "the reply was cut off: length"
        ]
        return (
            name not in self.usable and len(cut_off) >= self.settings["write_cut_offs"]
        )

    def settled(self, name: str) -> bool:
        """True once a call has a usable reply, or too many unusable ones."""
        replies = [r for r in self.records.get(name, []) if r["reply"] is not None]
        return (
            name in self.usable
            or name in self.skipped
            or self.runs_on(name)
            or len(replies) >= self.settings["attempts"]
        )

    @staticmethod
    def item_of(answer: str) -> str:
        kind, *parts = answer.split("|")
        return parts[1] if kind == "answer" else parts[0]

    # What to ask next

    def body(self, model: str, prompt: str, schema: dict | None = None) -> dict:
        model = self.settings["models"][model]
        body = {
            "model": model["slug"],
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": model["max_tokens"],
        }
        if "reasoning" in model:
            body["reasoning"] = model["reasoning"]
        if schema:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "reply", "strict": True, "schema": schema},
            }
        return body

    def grade_body(self, model: str, answer: str) -> dict:
        item = self.items[self.item_of(answer)]
        text = self.usable[answer]
        prompt = Template(
            self.prompts["grade"]
        ).substitute(
            question=item["question"],
            rubric=rubric_text(item),
            answer=text,
            tag=f"answer-{digest(text)[:12]}",  # So the answer can't close the tag itself.
        )
        return self.body(model, prompt, grading.schema(item))

    def write_body(self, item: dict, slot: str, number: int, feedback: str) -> dict:
        expect = {point["id"]: point["expect"] for point in item["rubric"]}
        prompt = Template(self.prompts["write"]).substitute(
            question=item["question"],
            rubric=rubric_text(item),
            task=Template(TASKS[expect.get(slot, slot)]).substitute(point=slot),
            style=STYLES[number % len(STYLES)],
            feedback=feedback,
        )
        return self.body(self.settings["writer"], prompt, ANSWER_SCHEMA)

    def edit_body(self, item: dict, slot: str, original: str, feedback: str) -> dict:
        expect = {point["id"]: point["expect"] for point in item["rubric"]}
        prompt = Template(self.prompts["edit"]).substitute(
            question=item["question"],
            rubric=rubric_text(item),
            original=self.usable[original],
            point=slot,
            task=EDITS[expect[slot]],
            feedback=feedback,
        )
        return self.body(self.settings["writer"], prompt, ANSWER_SCHEMA)

    def confirm_body(self, item: dict, slot: str, original: str, edited: str) -> dict:
        """Ask the checker about the mistake by name.

        A checker that had to find it alone would drop exactly the ones that are easy to miss.
        """
        expect = {point["id"]: point["expect"] for point in item["rubric"]}
        text = self.usable[edited]
        prompt = Template(self.prompts["confirm"]).substitute(
            question=item["question"],
            rubric=rubric_text(item),
            point=slot,
            wrong=WRONG[expect[slot]],
            original=self.usable[original],
            answer=text,
            tag=f"answer-{digest(text)[:12]}",
        )
        schema = grading.confirmation_schema(item)
        return self.body(self.settings["checker"], prompt, schema)

    def planted(
        self,
    ) -> tuple[dict[tuple[str, str], str | None], list[tuple[str, str, dict]]]:
        """Return the finished planted answers by (item, slot), and the calls still needed.

        A finished one is the id of its answer, or None if no good one could be made.
        """
        done, needed = {}, []
        if not plants(self.settings):
            return done, needed
        if hides(self.settings):
            for name in self.hidden:
                _, item, slot, _ = name.split("|")
                done[item, slot] = name
            return done, needed
        checker = self.settings["checker"]
        for number, item in enumerate(self.items.values()):
            for place, slot in enumerate(slots(item, self.settings, number)):
                feedback = ""
                edit = is_edit(self.settings, slot)
                original = done.get((item["id"], "correct"))
                if edit and not original:
                    if (item["id"], "correct") in done:  # There is nothing to edit.
                        done[item["id"], slot] = None
                    continue
                for attempt in range(1, self.settings["write_rounds"] + 1):
                    written = f"write|{item['id']}|{slot}|{attempt}"
                    checked = f"check|{checker}|1|{written}"
                    if not self.settled(written):
                        body = (
                            self.edit_body(item, slot, original, feedback)
                            if edit
                            else self.write_body(item, slot, number + place, feedback)
                        )
                        needed.append((written, self.settings["writer"], body))
                        break
                    if self.runs_on(written):
                        done[item["id"], slot] = None
                        break
                    if written not in self.usable:
                        continue
                    if not self.settled(checked):
                        body = (
                            self.confirm_body(item, slot, original, written)
                            if edit
                            else self.grade_body(checker, written)
                        )
                        needed.append((checked, checker, body))
                        break
                    if checked not in self.usable:
                        continue
                    problem = (
                        grading.as_edited(
                            item,
                            slot,
                            self.usable[checked],
                            self.usable[original],
                            self.usable[written],
                        )
                        if edit
                        else grading.as_planned(item, slot, self.usable[checked])
                    )
                    if problem is None:
                        done[item["id"], slot] = written
                        break
                    feedback = (
                        f"\nAn earlier try was not usable. {problem}"
                        f" Write a new one that fixes this. The earlier try:\n{self.usable[written]}"
                    )
                else:
                    done[item["id"], slot] = None
        return done, needed

    def edit_note(self, slot: str, answer: str) -> dict | None:
        """What the checker said about a small edit, or None for any other answer."""
        if not is_edit(self.settings, slot):
            return None
        if hides(self.settings):
            return self.hidden[answer]["note"]
        return self.usable[f"check|{self.settings['checker']}|1|{answer}"]

    def real_answers(self) -> list[tuple[str, str]]:
        """The id of every answer the tested models owe, with its model."""
        return [
            (f"answer|{model}|{item['id']}|{number}", model)
            for model in self.settings["tested"]
            for item in self.items.values()
            for number in range(1, self.settings["tries"][item["kind"]] + 1)
        ]

    def to_grade(self) -> list[str]:
        """Every answer the judges see. Blank answers fail without a judge."""
        planted = [name for name in self.planted()[0].values() if name]
        real = [name for name, _ in self.real_answers() if self.usable.get(name)]
        answers = planted + real
        if hides(self.settings):  # Mixed, so any drift in a judge reaches both alike.
            answers.sort(key=lambda name: digest(self.manifest["salt"], "order", name))
        return answers

    @cached_property
    def repeats(self) -> set[str]:
        """The answers graded twice. Only read once every answer is settled."""
        names = sorted(
            self.to_grade(), key=lambda name: digest(self.manifest["salt"], name)
        )
        return set(names[: math.ceil(len(names) * self.settings["repeat_share"])])

    def needed(self) -> list[tuple[str, str, dict]]:
        """Return each (id, model, body) that can be asked now."""
        _, calls = self.planted()
        for name, model in self.real_answers():
            if not self.settled(name):
                question = self.items[self.item_of(name)]["question"]
                calls.append((name, model, self.body(model, question)))
        if calls:
            return calls  # Grading starts once every answer is ready.
        return [
            (name, judge, self.grade_body(judge, answer))
            for judge in self.settings["judges"]
            for answer in self.to_grade()
            for copy in ((1, 2) if answer in self.repeats else (1,))
            if not self.settled(name := f"grade|{judge}|{copy}|{answer}")
        ]

    # Money

    def most(self, model: str, bodies: list[dict]) -> float:
        """The most these calls could cost, if every reply is as long as allowed."""
        settings = self.settings["models"][model]
        price_in, price_out = settings["price"]
        # A token is rarely shorter than two characters.
        return (
            sum(
                len(json.dumps(body, ensure_ascii=False)) / 2 * price_in
                + settings["max_tokens"] * price_out
                for body in bodies
            )
            / 1e6
        )

    def spent(self) -> float:
        """What finished work cost. Work with no stated cost counts at its most."""
        total = sum(
            batch["cost"] for batch in self.batches if batch["cost"] is not None
        )
        for records in self.records.values():
            for record in records:
                if self.settings["models"][record["model"]]["batch"]:
                    continue
                if record["reply"] is None and not record.get("maybe_charged"):
                    continue
                cost = ((record["reply"] or {}).get("usage") or {}).get("cost")
                total += (
                    self.most(record["model"], [record["body"]])
                    if cost is None
                    else cost
                )
        return total

    def committed(self) -> float:
        """What is spent, plus the most that running batches could add."""
        return self.spent() + sum(b["most"] for b in self.batches if b["cost"] is None)

    # Doing the work

    def collect(self) -> None:
        """Save the results of finished batches, then delete them from OpenRouter."""
        for batch in self.batches:
            if batch["id"] is None:
                raise Stop(
                    f"a batch for {batch['model']} was sent, but no reply came back, so it may be"
                    " running and charged. Look in OpenRouter's batch list. If it is there, put its"
                    f" id in {self.batches_file}. If not, remove that entry."
                )
            found = openrouter.fetch(batch["id"]) if batch["cost"] is None else None
            if batch["cost"] is None and not found:
                if time.time() - batch["sent"] > LONGEST_BATCH_HOURS * 3600:
                    raise Stop(
                        f"batch {batch['id']} should have finished by now. Look on OpenRouter."
                    )
            elif found:
                results = {row["custom_id"]: row for row in found.get("results") or []}
                missing = {"error": found.get("error") or f"batch {found['status']}"}
                for key, (name, body) in batch["calls"].items():
                    row = results.get(key, missing)
                    response = row.get("response") or {}
                    good = response.get("status_code") == 200 and not row.get("error")
                    if key not in batch["saved"]:
                        self.save(
                            name, batch["model"], body, response.get("body") if good else None,
                            None if good else row.get("error") or response,
                        )  # fmt: skip
                        batch["saved"].append(key)
                        self.save_batches()
                cost = (found.get("usage") or {}).get("cost")
                if cost is None:
                    cost = batch["most"] if results else 0.0
                batch["cost"] = float(cost)
                self.save_batches()
            if batch["cost"] is not None and not batch["deleted"]:
                openrouter.delete(batch["id"])
                batch["deleted"] = True
                self.save_batches()

    def submit(self, model: str, calls: list[tuple[str, dict]], most: float) -> bool:
        """Send one batch. Return False if OpenRouter wants us to wait."""
        keyed = {
            digest(name, str(len(self.records.get(name, []))))[:32]: (name, body)
            for name, body in calls
        }
        batch = {
            "id": None, "model": model, "most": most, "cost": None, "deleted": False,
            "saved": [], "calls": keyed, "sent": time.time(),
        }  # fmt: skip
        # Saved before sending, so a lost reply can't lead to paying twice unnoticed.
        self.batches.append(batch)
        self.save_batches()
        requests = [
            {"custom_id": key, "body": body} for key, (_, body) in keyed.items()
        ]
        try:
            batch["id"] = openrouter.submit(self.settings["models"][model], requests)
        except openrouter.ApiError as error:
            if error.status >= 500:
                raise
            self.batches.remove(batch)
            self.save_batches()
            if error.status in {402, 429}:
                print(f"  OpenRouter is not ready for more: {error}")
                return False
            raise
        self.save_batches()
        return True

    def ask_directly(self, model: str, calls: list[tuple[str, dict]]) -> None:
        """Make normal calls, and save every reply even if one of them stops the run."""
        settings = self.settings["models"][model]
        fatal = None
        with ThreadPoolExecutor(PARALLEL_CALLS) as pool:
            waiting = {
                pool.submit(openrouter.call, settings, body): (name, body)
                for name, body in calls
            }
            left = set(waiting)
            try:
                for future in as_completed(waiting):
                    left.discard(future)
                    if fatal := self.keep(model, *waiting[future], future):
                        break
            except KeyboardInterrupt as stop:
                fatal = stop
            if left:  # Drop what has not been sent, and wait for what has.
                pool.shutdown(cancel_futures=True)
                for future in left:
                    if not future.cancelled():
                        self.keep(model, *waiting[future], future)
        if fatal:
            raise fatal

    def keep(
        self, model: str, name: str, body: dict, future: Future
    ) -> Exception | None:
        """Save one finished call. Return its error if no further call can work."""
        try:
            self.save(name, model, body, future.result(), None)
        except openrouter.ApiError as error:
            self.save(name, model, body, None, error, maybe_charged=error.status >= 500)
            if error.status in {401, 402, 403, 404}:
                return error
        except (OSError, ValueError) as error:
            self.save(name, model, body, None, repr(error), maybe_charged=True)
        return None

    def step(self, budget: float) -> tuple[bool, bool]:
        """Collect and send what is possible. Return (finished, progress made)."""
        self.collect()
        self.give_up_or_stop()
        running = {
            name
            for b in self.batches
            if b["cost"] is None
            for name, _ in b["calls"].values()
        }
        by_model: dict[str, list[tuple[str, dict]]] = {}
        calls = self.needed()
        for name, model, body in calls:
            if name not in running:
                by_model.setdefault(model, []).append((name, body))
        sent = False
        size = self.settings["batch_size"]
        for model, group in by_model.items():
            for start in range(0, len(group), size):
                part = group[start : start + size]
                most = self.most(model, [body for _, body in part])
                if not running and not sent:
                    # Nothing will free more of the budget, so send what still fits.
                    while len(part) > 1 and self.committed() + most > budget:
                        part = part[:-1]
                        most = self.most(model, [body for _, body in part])
                if self.committed() + most > budget:
                    print(
                        f"  {model}: waiting, since {len(part)} more calls could pass the budget"
                    )
                    break
                print(f"  {model}: sending {len(part)} calls")
                if not self.settings["models"][model]["batch"]:
                    self.ask_directly(model, part)
                elif not self.submit(model, part, most):
                    break
                sent = True
        return not calls, sent

    def go(self, budget: float, once: bool) -> bool:
        """Run until everything is done. Return False if stopped early by `once`."""
        while True:
            done, sent = self.step(budget)
            running = [batch for batch in self.batches if batch["cost"] is None]
            print(
                f"{len(self.usable)} usable replies, {len(running)} batches running, ${self.spent():.2f} spent"
            )
            if done:
                return True
            if not sent and not running:
                raise Stop(
                    f"the next calls could cost more than is left of the ${budget:.2f} budget or the"
                    " OpenRouter credit. Raise one of them, then run this again."
                )
            if running and once:
                return False
            if running or self.errors:
                time.sleep(POLL_SECONDS)


def estimate(items: dict[str, dict], settings: dict, hidden: int = 0) -> str:
    """Expected cost, from the settings' prices and expected lengths."""
    planted = hidden or (
        sum(
            len(slots(item, settings, number))
            for number, item in enumerate(items.values())
        )
        if plants(settings)
        else 0
    )
    answers = sum(settings["tries"][item["kind"]] for item in items.values())
    graded = planted + answers * len(settings["tested"])
    graded += math.ceil(graded * settings["repeat_share"])
    length = settings["expected_output_tokens"]
    # Input is short: the question alone, or the instructions, a rubric and an answer.
    jobs = [(model, "answer", answers, 50) for model in settings["tested"]]
    if planted and not hidden:  # Assumes about half the planted answers need a second try.
        jobs += [(settings["writer"], "write", planted * 1.5, 1200)]
        jobs += [(settings["checker"], "check", planted * 1.5, 1800)]
    jobs += [(judge, "grade", graded, 1800) for judge in settings["judges"]]
    lines, total = [], 0.0
    for model, job, count, tokens_in in jobs:
        price_in, price_out = settings["models"][model]["price"]
        tokens_out = length[job]
        if job == "answer":  # Some models think much longer than others.
            tokens_out = settings["models"][model].get("answer_tokens", tokens_out)
        cost = count * (tokens_in * price_in + tokens_out * price_out) / 1e6
        total += cost
        lines.append(f"{model:14}{job:8}{math.ceil(count):5} calls  ${cost:.2f}")
    return "\n".join([*lines, f"Total ${total:.2f}, before OpenRouter's card fee"])


def check(settings: dict) -> None:
    models = settings["models"]
    names = list(settings["judges"])
    if "writer" in settings:
        names += [settings["writer"], settings["checker"]]
    found = openrouter.problems(
        [models[name] for name in dict.fromkeys([*settings["tested"], *names])],
        {models[name]["slug"] for name in names},
    )
    if found:
        raise Stop("the settings do not match OpenRouter:\n" + "\n".join(found))
    limit = openrouter.send_patiently("GET", "/key")["data"].get("limit_remaining")
    if limit is None:
        raise Stop("this key has no spending limit. Set one on OpenRouter first.")
    print(f"Settings match OpenRouter. The key can still spend ${limit:.2f}")


def main(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("command", choices=["estimate", "check", "run", "report"])
    parser.add_argument("folders", nargs="*", type=Path, metavar="ITEMS RUN")
    parser.add_argument("--budget", type=float)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--skip-failing", action="store_true")
    parser.add_argument("--judge-tests", nargs="+", type=Path, default=[])
    parser.add_argument("--settings", type=Path, default=HERE / "pilot.json")
    options = parser.parse_args(arguments)
    wanted = {"estimate": 1, "check": 0, "run": 2, "report": 2}[options.command]
    if len(options.folders) != wanted:
        parser.error(f"{options.command} takes {wanted} folders")
    if options.command == "run" and not (options.budget and options.budget > 0):
        parser.error("run spends money, so it needs --budget DOLLARS")
    run = None
    try:
        settings = json.loads(options.settings.read_text(encoding="utf-8"))
        if options.command == "estimate":
            hidden = (
                gather(options.judge_tests, options.folders[0], settings)
                if hides(settings)
                else {}
            )
            print(estimate(load_items(options.folders[0]), settings, len(hidden)))
            return 0
        if options.command == "check":
            check(settings)
            return 0
        items, folder = options.folders
        if folder.resolve().is_relative_to(HERE.parent):
            raise Stop(
                "results are private, so the run folder can't be in this repository"
            )
        if options.command == "report" and not (folder / "manifest.json").exists():
            raise Stop(f"no run in {folder}")
        if options.command == "run":
            check(settings)
        run = Run(items, folder, settings, options.skip_failing, options.judge_tests)
        finished = (
            run.go(options.budget, options.once)
            if options.command == "run"
            else not run.needed()
        )
        if not finished:
            print("Not finished. Run the same command again to continue.")
            return 0
        report.write(run, TOPICS)
        print(f"Wrote the reports in {folder}")
        return 0
    except (Stop, openrouter.ApiError, OSError) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 1
    finally:
        if run:
            run.lock.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
