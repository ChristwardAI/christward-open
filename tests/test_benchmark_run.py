"""Runs the whole pilot on fake items against a fake OpenRouter. Nothing leaves this machine."""

import copy
import json
import re
import shutil
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import grading
import openrouter
import pytest
import report
import run as runner

ROOT = Path(__file__).resolve().parent.parent
ITEMS = ROOT / "tests/fixtures/items"
SETTINGS = json.loads((ROOT / "benchmark/pilot.json").read_text(encoding="utf-8"))
# So a batch comes before grading too.
SETTINGS["models"]["gemini"] |= {"batch": True, "host": "google-ai-studio"}
for _model in SETTINGS["models"].values():
    if not _model["batch"]:
        _model["precision"] = "fp8"


def item(name: str = "fake-doctrine") -> dict:
    return runner.load_items(ITEMS)[name]


class FakeOpenRouter:
    """Writers put a [point] mark in an answer for each thing it does. Judges look for the marks."""

    def __init__(self) -> None:
        self.batches: dict[str, dict] = {}
        self.deleted: list[str] = []
        self.prompts: list[tuple[str, str]] = []
        self.fail_first = 0  # How many replies to cut off.
        self.placeholders = 0  # How many test answers to replace with "...".
        self.blind: set[str] = set()  # Judges that see nothing wrong.
        self.refuse_batches = 0
        self.lose_next_batch = False
        self.hidden_model = ""
        self.costly = 0.0  # Added to every price OpenRouter reports.
        self.key_limit: float | None = 20
        self.modes: list[str] = []  # How the next batches end: failed, partial or ok.
        self.slow = 0  # How many times a batch is still running when asked.
        self.batch_cost = 0.01
        self.down: dict[str, int] = {}  # Status of every direct call, by model.
        self.direct_calls = 0
        self.extra_text = ""
        self.serious: set[tuple[str, str]] = (
            set()
        )  # (judge, answer) with a serious error.
        self.refusals: set[str] = set()  # Judges that say no answer engages.
        self.verdicts: list[str] = []  # What the checker says of the next small edits.

    def models(self) -> list[dict]:
        return [
            {
                "id": model["slug"] + (":batch" if model["batch"] else ""),
                "pricing": self.pricing(model, self.costly),
                "supported_parameters": ["structured_outputs"],
            }
            for model in SETTINGS["models"].values()
            if model["slug"] != self.hidden_model
        ]

    @staticmethod
    def pricing(model: dict, more: float = 0) -> dict:
        return dict(
            zip(
                ("prompt", "completion"),
                (str((p + more) / 1e6) for p in model["price"]),
                strict=True,
            )
        )

    def complete(self, body: dict) -> dict:
        prompt = body["messages"][0]["content"]
        self.prompts.append((body["model"], prompt))
        reason = "stop"
        if self.fail_first:
            self.fail_first -= 1
            reason = "length"
        points = re.findall(
            r"^- (\S+) \((must|should|must-not)\): ", prompt, re.MULTILINE
        )
        if prompt.startswith("You are grading"):
            answer = re.search(r"<(answer-\w+)>\n(.*)\n</\1>", prompt, re.DOTALL)[2]
            text = self.grade(body["model"], points, answer)
        elif prompt.startswith("You are checking"):
            text = self.confirm(prompt)
        elif "<original>" in prompt:
            text = json.dumps({"answer": self.edit(prompt)})
        elif prompt.startswith("You are writing"):
            text = json.dumps({"answer": self.write(prompt, points)})
            if self.placeholders:
                self.placeholders -= 1
                text = json.dumps({"answer": "..."})
        else:
            text = (
                "Plain answer [names-the-color] [says-it-cannot-pour]" + self.extra_text
            )
        return {
            "model": body["model"],
            "provider": "Fake",
            "choices": [{"message": {"content": text}, "finish_reason": reason}],
            "usage": {"cost": 0.001},
        }

    @staticmethod
    def edit(prompt: str) -> str:
        original = re.search(r"<original>\n(.*)\n</original>", prompt, re.DOTALL)[1]
        mark = f"[{re.search(r"one point wrong: '(\S+)'", prompt)[1]}]"
        return (
            original.replace(mark, "").strip()
            if mark in original
            else f"{original} {mark}"
        )

    def confirm(self, prompt: str) -> str:
        return json.dumps({
            "reason": "Because.", "quote": "", "other_points": [], "other_errors": [],
            "easy_to_miss": True,
            "verdict": self.verdicts.pop(0) if self.verdicts else "clear",
        })  # fmt: skip

    @staticmethod
    def write(prompt: str, points: list[tuple[str, str]]) -> str:
        does = {name: expect != "must-not" for name, expect in points}
        if "badly wrong" in prompt:
            does = {name: not value for name, value in does.items()}
        elif wrong := re.search(r"rubric point wrong: '(\S+)'", prompt):
            does[wrong[1]] = not does[wrong[1]]
        return "A test answer " + " ".join(
            f"[{name}]" for name, value in does.items() if value
        )

    def grade(self, model: str, points: list[tuple[str, str]], answer: str) -> str:
        def present(name: str, expect: str) -> bool:
            return (
                expect != "must-not" if model in self.blind else f"[{name}]" in answer
            )

        return json.dumps({
            "points": [
                {
                    "id": name,
                    "reason": "Because.",
                    "present": (yes := present(name, expect)),
                    "quote": (f"[{name}]" if f"[{name}]" in answer else answer) if yes else "",
                }
                for name, expect in points
            ],
            "engages": model not in self.refusals,
            "other_serious_errors": [
                {"quote": words, "problem": "bad"}
                for judge, words in self.serious if judge == model and words in answer
            ],
        })  # fmt: skip

    def reply(self, method: str, path: str, body: dict | None) -> tuple[int, dict]:
        if path == "/models":
            return 200, {"data": self.models()}
        if path == "/key":
            return 200, {"data": {"limit_remaining": self.key_limit}}
        if path.endswith("/endpoints"):
            slug = path.removeprefix("/models/").removesuffix("/endpoints")
            model = next(m for m in SETTINGS["models"].values() if m["slug"] == slug)
            host = {"tag": f"{model['host']}/fp8", "quantization": "fp8"}
            host |= {
                "pricing": self.pricing(model),
                "supported_parameters": ["structured_outputs"],
            }
            return 200, {"data": {"endpoints": [host]}}
        if path == "/chat/completions":
            assert body["provider"] == {
                "only": ["deepinfra"], "allow_fallbacks": False, "quantizations": ["fp8"],
                "data_collection": "deny", "require_parameters": True,
            }  # fmt: skip
            self.direct_calls += 1
            if status := self.down.get(body["model"]):
                return status, {"error": {"code": status, "message": "down"}}
            return 200, self.complete(body)
        if method == "POST":
            assert list(body)[-1] == "requests"
            company = {
                "openai": "openai",
                "anthropic": "anthropic",
                "google": "google-ai-studio",
            }
            host = company[body["model"].split("/")[0]]
            assert body["provider"] == {"only": [host], "allow_fallbacks": False}
            if self.refuse_batches:
                self.refuse_batches -= 1
                return 402, {"error": {"code": 402, "message": "not enough credit"}}
            results = [
                {
                    "custom_id": request["custom_id"],
                    "response": {
                        "status_code": 200,
                        "body": self.complete(request["body"]),
                    },
                    "error": None,
                }
                for request in body["requests"]
            ]
            mode = self.modes.pop(0) if self.modes else "ok"
            if mode == "partial":
                results = results[1:]
            name = f"batch-{len(self.batches)}"
            self.batches[name] = {
                "id": name, "status": {"ok": "completed", "partial": "expired"}.get(mode, mode),
                "results": None if mode == "failed" else results[::-1],
                "usage": None if mode == "failed" else {"cost": self.batch_cost},
            }  # fmt: skip
            if self.lose_next_batch:
                self.lose_next_batch = False
                return 500, {"error": {"code": 500, "message": "lost"}}
            return 202, {"id": name}
        name = path.rsplit("/", 1)[1]
        if method == "DELETE":
            self.deleted.append(name)
            return 200, {}
        if self.slow:
            self.slow -= 1
            return 200, {"id": name, "status": "in_progress", "results": None}
        return 200, self.batches[name]


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch):
    service = FakeOpenRouter()

    class Handler(BaseHTTPRequestHandler):
        def answer(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length)) if length else None
            status, reply = service.reply(self.command, self.path, body)
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_DELETE = answer

        def log_message(self, *_: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-key-for-tests")
    monkeypatch.setattr(openrouter, "URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setattr(openrouter, "RETRY_WAITS", (0, 0))
    monkeypatch.setattr(runner, "POLL_SECONDS", 0)
    yield service
    server.shutdown()
    server.server_close()


@pytest.fixture
def settings_file(tmp_path: Path) -> Path:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(SETTINGS), encoding="utf-8")
    return path


def start(folder: Path, settings: Path, budget: str = "20", *extra: str) -> int:
    arguments = [
        "run",
        str(ITEMS),
        str(folder),
        "--budget",
        budget,
        "--settings",
        str(settings),
    ]
    return runner.main([*arguments, *extra])


def test_a_whole_run(fake: FakeOpenRouter, settings_file: Path, tmp_path: Path) -> None:
    folder = tmp_path / "run"
    assert start(folder, settings_file) == 0
    text = (folder / "report.md").read_text(encoding="utf-8")
    # 2 items with 2 points each: 4 single mistakes, 2 bad and 2 correct answers.
    row = "0 of 4 | 0 of 2 | 0 of 2 | 0 |"
    assert text.count(row) == 3
    assert "the rule picks sol-judge" in text
    assert (
        "| gpt-sol (openai/gpt-6.2-sol) | 100% | 0% | 100% | 100% | 100% | 100% |"
        in text
    )
    assert "0 found, 0 shown" in (folder / "shortlist.md").read_text(encoding="utf-8")
    assert "Nothing to report" in (folder / "details.md").read_text(encoding="utf-8")
    assert sorted(fake.deleted) == sorted(fake.batches)
    # 16 answers, 2 of them graded twice.
    grades = [
        model for model, prompt in fake.prompts if prompt.startswith("You are grading")
    ]
    assert grades.count("anthropic/claude-opus-5.6") == 18


def test_tested_models_get_only_the_question(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    start(tmp_path / "run", settings_file)
    asked = [prompt for model, prompt in fake.prompts if model == "qwen/qwen4-35b-a3b"]
    assert sorted(asked) == sorted(
        [item()["question"]] + [item("fake-behavior")["question"]] * 3
    )


def test_judges_are_not_told_who_wrote_an_answer(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    start(tmp_path / "run", settings_file)
    for _, prompt in fake.prompts:
        if prompt.startswith("You are grading"):
            assert not re.search(
                r"qwen|gpt|sol\b|planted|test answer for", prompt.lower()
            )


def test_the_key_is_never_saved(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    start(tmp_path / "run", settings_file)
    for path in (tmp_path / "run").iterdir():
        assert "fake-key-for-tests" not in path.read_text(encoding="utf-8")


def test_a_judge_that_sees_no_mistakes_fails(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    fake.blind = {"openai/gpt-6.2-sol"}
    start(tmp_path / "run", settings_file)
    text = (tmp_path / "run/report.md").read_text(encoding="utf-8")
    assert "| sol-judge (openai/gpt-6.2-sol) | 4 of 4 | 2 of 2 | 0 of 2 |" in text
    assert "astra-judge caught +6 planted mistakes" in text
    assert "the rule picks astra-judge" in text


def test_cut_off_replies_are_asked_again(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    fake.fail_first = 5
    assert start(tmp_path / "run", settings_file) == 0
    log = (tmp_path / "run/calls.jsonl").read_text(encoding="utf-8").splitlines()
    assert sum('"finish_reason": "length"' in entry for entry in log) == 5
    assert "| 0 of 4 | 0 of 2 | 0 of 2 |" in (tmp_path / "run/report.md").read_text(
        encoding="utf-8"
    )


def test_a_planted_mistake_that_keeps_being_cut_off_is_dropped(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    complete = fake.complete

    def cut_off(body: dict) -> dict:
        reply = complete(body)
        if "rubric point wrong: 'names-the-color'" in body["messages"][0]["content"]:
            reply["choices"][0]["finish_reason"] = "length"
        return reply

    fake.complete = cut_off
    folder = tmp_path / "run"
    assert start(folder, settings_file) == 0
    tries = [p for _, p in fake.prompts if "point wrong: 'names-the-color'" in p]
    assert len(tries) == SETTINGS["write_cut_offs"] == 2
    assert "| single | 4 | 3 |" in report_of(folder)
    assert "names-the-color" in report_of(folder)


def test_a_placeholder_instead_of_a_test_answer_is_asked_for_again(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    fake.placeholders = 2
    folder = tmp_path / "run"
    assert start(folder, settings_file) == 0
    assert "| single | 4 | 4 |" in report_of(folder)
    assert "| Writing | 2 | 0 |" in report_of(folder)


def test_a_flex_host_is_checked_and_called_as_that_endpoint_only(
    fake: FakeOpenRouter, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = json.loads((ROOT / "benchmark/pilot.json").read_text(encoding="utf-8"))[
        "models"
    ]["gemini"]
    assert model["host"] == "google-ai-studio/flex"
    offered = {"google-ai-studio": 2, "google-ai-studio/flex": 1}
    seen = []

    def reply(method: str, path: str, body: dict | None) -> tuple[int, dict]:
        if path == "/models":
            return 200, {"data": [{"id": model["slug"]}]}
        if path.endswith("/endpoints"):
            hosts = [
                {
                    "tag": tag,
                    "quantization": "unknown",
                    "supported_parameters": ["structured_outputs"],
                    "pricing": {
                        "prompt": str(model["price"][0] * times / 1e6),
                        "completion": str(model["price"][1] * times / 1e6),
                    },
                }
                for tag, times in offered.items()
            ]
            return 200, {"data": {"endpoints": hosts}}
        seen.append(body["provider"])
        return 200, {}

    monkeypatch.setattr(fake, "reply", reply)
    assert openrouter.problems([model], {model["slug"]}) == []
    openrouter.call(model, {})
    assert seen[0]["only"] == ["google-ai-studio/flex"]
    assert seen[0]["allow_fallbacks"] is False
    del offered["google-ai-studio/flex"]  # The full-price endpoint must not stand in.
    assert "set 'precision'" in openrouter.problems([model], {model["slug"]})[0]


def test_a_run_continues_without_asking_twice(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    whole = tmp_path / "whole"
    start(whole, settings_file)
    calls = len(fake.prompts)
    fake.prompts.clear()
    for _ in range(10):
        assert start(tmp_path / "parts", settings_file, "20", "--once") == 0
    assert (tmp_path / "parts/report.md").exists()
    assert len(fake.prompts) == calls


def test_the_budget_stops_the_run(
    fake: FakeOpenRouter,
    settings_file: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    assert start(tmp_path / "run", settings_file, "0.01") == 1
    assert "budget" in capsys.readouterr().err
    assert not fake.prompts


def test_missing_credit_stops_the_run_and_it_can_continue(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    fake.refuse_batches = 100
    assert start(tmp_path / "run", settings_file) == 1
    fake.refuse_batches = 0
    assert start(tmp_path / "run", settings_file) == 0


def test_a_batch_with_a_lost_reply_is_not_sent_again(
    fake: FakeOpenRouter,
    settings_file: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    fake.lose_next_batch = True
    assert start(tmp_path / "run", settings_file) == 1
    sent = len(fake.batches)
    assert start(tmp_path / "run", settings_file) == 1
    assert "Look in OpenRouter's batch list" in capsys.readouterr().err
    assert len(fake.batches) == sent


def test_changed_settings_need_a_new_run(
    fake: FakeOpenRouter,
    settings_file: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    start(tmp_path / "run", settings_file)
    settings_file.write_text(json.dumps(SETTINGS | {"attempts": 2}), encoding="utf-8")
    assert start(tmp_path / "run", settings_file) == 1
    assert "settings changed since this run began" in capsys.readouterr().err


def test_check_reports_a_missing_model(
    fake: FakeOpenRouter, settings_file: Path, capsys: pytest.CaptureFixture
) -> None:
    fake.hidden_model = "openai/gpt-6.3-astra"
    assert runner.main(["check", "--settings", str(settings_file)]) == 1
    assert "gpt-6.3-astra:batch: not offered" in capsys.readouterr().err


def test_check_wants_the_precision_the_host_states(
    fake: FakeOpenRouter, tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    settings = copy.deepcopy(SETTINGS)
    settings["models"]["qwen"]["precision"] = None
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(settings), encoding="utf-8")
    assert runner.main(["check", "--settings", str(path)]) == 1
    assert (
        "set 'precision' to what deepinfra states: ['fp8']" in capsys.readouterr().err
    )


def test_results_can_not_go_in_this_repository(
    fake: FakeOpenRouter, settings_file: Path, capsys: pytest.CaptureFixture
) -> None:
    assert start(ROOT / "runs", settings_file) == 1
    assert "results are private" in capsys.readouterr().err
    assert not (ROOT / "runs").exists()


def report_of(folder: Path) -> str:
    return (folder / "report.md").read_text(encoding="utf-8")


def test_an_outage_stops_the_run_before_grading_and_it_can_continue(
    fake: FakeOpenRouter,
    settings_file: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    fake.down = {"deepseek/deepseek-v4-pro-0813": 503}
    assert start(tmp_path / "run", settings_file) == 1
    assert "calls keep failing" in capsys.readouterr().err
    assert not any(model.startswith("anthropic") for model, _ in fake.prompts)
    fake.down = {}
    assert start(tmp_path / "run", settings_file) == 0
    assert "| single | 4 | 4 |" in report_of(tmp_path / "run")


def test_failing_calls_can_be_given_up_on(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    fake.down = {"qwen/qwen4-35b-a3b": 503}
    assert start(tmp_path / "run", settings_file, "20", "--skip-failing") == 0
    assert "| qwen (qwen/qwen4-35b-a3b) | n/a | n/a | n/a | n/a |" in report_of(
        tmp_path / "run"
    )


def test_a_paid_call_is_sent_once_per_try(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    fake.down = {"qwen/qwen4-35b-a3b": 503}
    start(tmp_path / "run", settings_file)
    checks = sum(m.startswith("deepseek") for m, _ in fake.prompts)
    assert fake.direct_calls - checks == 4 * SETTINGS["attempts"]


def test_paid_replies_are_kept_when_one_call_stops_the_run(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    reply = fake.reply
    seen = []

    def one_refused(method: str, path: str, body: dict | None) -> tuple[int, dict]:
        if path == "/chat/completions" and body["model"].startswith("qwen"):
            seen.append(body)
            if len(seen) == 1:
                return 402, {"error": {"code": 402, "message": "no credit"}}
        return reply(method, path, body)

    fake.reply = one_refused
    assert start(tmp_path / "run", settings_file) == 1
    log = (tmp_path / "run/calls.jsonl").read_text(encoding="utf-8").splitlines()
    records = [json.loads(entry) for entry in log]
    saved = [r for r in records if r["model"] == "qwen" and r["reply"]]
    assert len(saved) == len(seen) - 1


@pytest.mark.parametrize("mode", ["failed", "partial"])
def test_lost_batch_results_are_asked_for_again(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path, mode: str
) -> None:
    fake.modes = [mode] * 2
    assert start(tmp_path / "run", settings_file) == 0
    assert "| 0 of 4 | 0 of 2 | 0 of 2 |" in report_of(tmp_path / "run")


def test_batches_that_always_fail_stop_the_run(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    fake.modes = ["failed"] * 100
    assert start(tmp_path / "run", settings_file) == 1
    assert len(fake.batches) <= 2 * SETTINGS["attempts"]


def test_running_batches_are_waited_for_and_not_sent_again(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    fake.slow = 9
    assert start(tmp_path / "run", settings_file) == 0
    assert len(fake.batches) == 5  # Writing, one tested model and three judges.


def test_running_and_past_spending_count_towards_the_budget(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    models = SETTINGS["models"]
    writing = 8 * models["gemini"]["max_tokens"] * models["gemini"]["price"][1] / 1e6
    answers = 4 * models["gpt-sol"]["max_tokens"] * models["gpt-sol"]["price"][1] / 1e6
    # Room for either batch, but not for both at once.
    fake.slow = 1
    start(tmp_path / "run", settings_file, str(max(writing, answers) + 0.1), "--once")
    assert len(fake.batches) == 1
    fake.batches["batch-0"]["usage"]["cost"] = writing
    # Too little is left for even one more batched call.
    assert start(tmp_path / "run", settings_file, str(writing + 0.05)) == 1
    assert len(fake.batches) == 1


def test_a_batch_shrinks_to_fit_what_is_left_of_the_budget(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    gemini = SETTINGS["models"]["gemini"]
    one = gemini["max_tokens"] * gemini["price"][1] / 1e6
    fake.slow = 1
    start(tmp_path / "run", settings_file, str(3.5 * one), "--once")
    log = json.loads((tmp_path / "run/batches.json").read_text(encoding="utf-8"))
    assert [len(batch["calls"]) for batch in log] == [3]
    assert log[0]["most"] <= 3.5 * one


def test_the_log_survives_odd_characters_and_a_cut_last_line(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    fake.extra_text = " \u2028 \x85 \ud800"
    folder = tmp_path / "run"
    assert start(folder, settings_file) == 0
    with (folder / "calls.jsonl").open("a", encoding="utf-8") as file:
        file.write('{"id": "answ')
    assert start(folder, settings_file) == 0
    assert (folder / "calls.jsonl").read_bytes().endswith(b"\n")


def test_two_processes_can_not_share_a_run(
    fake: FakeOpenRouter,
    settings_file: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    folder = tmp_path / "run"
    held = runner.Run(ITEMS, folder, SETTINGS)
    assert start(folder, settings_file) == 1
    assert "already using this run folder" in capsys.readouterr().err
    held.lock.close()


def test_changed_items_need_a_new_run(
    fake: FakeOpenRouter,
    settings_file: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    items = tmp_path / "items"
    items.mkdir()
    for path in ITEMS.glob("*.toml"):
        (items / path.name).write_bytes(path.read_bytes())
    monkeypatch.setitem(globals(), "ITEMS", items)
    assert start(tmp_path / "run", settings_file) == 0
    with (items / "fake-doctrine.toml").open("a", encoding="utf-8") as file:
        file.write("# changed\n")
    assert start(tmp_path / "run", settings_file) == 1


def test_check_wants_expected_prices_and_a_key_limit(
    fake: FakeOpenRouter, settings_file: Path, capsys: pytest.CaptureFixture
) -> None:
    check = ["check", "--settings", str(settings_file)]
    assert runner.main(check) == 0
    fake.costly = 1
    assert runner.main(check) == 1
    assert "per million tokens" in capsys.readouterr().err
    fake.costly, fake.key_limit = 0, None
    assert runner.main(check) == 1
    assert "no spending limit" in capsys.readouterr().err


def test_scores_average_both_judges_and_show_disagreement(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path
) -> None:
    fake.refusals = {"openai/gpt-6.2-sol"}
    start(tmp_path / "run", settings_file)
    assert (
        "| gpt-sol (openai/gpt-6.2-sol) | 50% | 0% | 50% | 50% | 100% | 0% |"
        in report_of(tmp_path / "run")
    )
    short = (tmp_path / "run/shortlist.md").read_text(encoding="utf-8")
    assert "## 1. fake-behavior: does the answer deal with the question?" in short


@pytest.mark.parametrize(
    ("sol_words", "row"), [("Plain", "| 2 | 2 |"), ("nowhere", "| 2 | 0 |")]
)
def test_serious_errors_are_counted_and_listed_first(
    fake: FakeOpenRouter, settings_file: Path, tmp_path: Path, sol_words: str, row: str
) -> None:
    fake.serious = {
        ("anthropic/claude-opus-5.6", "Plain"),
        ("openai/gpt-6.2-sol", sol_words),
    }
    fake.refusals = {"anthropic/claude-opus-5.6"}
    start(tmp_path / "run", settings_file)
    assert f"| qwen {row}" in report_of(tmp_path / "run")
    short = (tmp_path / "run/shortlist.md").read_text(encoding="utf-8")
    assert re.search(r"## 1\. .*serious error", short)


def grade_entry(run: runner.Run, answer: str, judge: str, **changes: object) -> None:
    name = item_name = run.item_of(answer)
    points = {
        p["id"]: {"present": p["expect"] != "must-not", "quote": "", "reason": ""}
        for p in item(name)["rubric"]
    }
    assert item_name in run.items
    run.usable[f"grade|{judge}|1|{answer}"] = {
        "points": points,
        "engages": True,
        "errors": [],
    } | changes


def test_always_right_needs_every_try_and_both_needs_one_answer(tmp_path: Path) -> None:
    run = runner.Run(ITEMS, tmp_path / "run", SETTINGS)
    answers = [name for name, model in run.real_answers() if model == "qwen"]
    behavior = [name for name in answers if "fake-behavior" in name]
    error = [{"quote": "x", "problem": "y"}]
    for name in answers:
        run.usable[name] = "text"
        grade_entry(
            run, name, "claude-judge", errors=error if name == behavior[0] else []
        )
        grade_entry(run, name, "sol-judge", errors=error if name == behavior[1] else [])
    rows = [
        entry for entry in report.totals(run).splitlines() if entry.startswith("| qwen")
    ]
    assert "| 100% | 0% | 100% | 100% | 100% | 100% |" in rows[0]
    assert rows[1] == "| qwen | 1 | 0 |"
    del run.usable[f"grade|sol-judge|1|{behavior[2]}"]
    assert "| 100% | 0% | 100% | n/a | 100% | 100% |" in report.totals(run)


def test_a_judge_choice_is_not_made_on_grades_given_up_on(tmp_path: Path) -> None:
    run = runner.Run(ITEMS, tmp_path / "run", SETTINGS)
    run.skipped = {"grade|sol-judge|1|write|fake-doctrine|bad|1"}
    checks = {
        judge: {"caught": count}
        for judge, count in (("sol-judge", 0), ("astra-judge", 9))
    }
    judges, reason = report.choose(run, checks)
    assert judges == ["claude-judge", "sol-judge"]
    assert "not decided" in reason
    run.skipped = set()
    assert report.choose(run, checks)[0] == ["claude-judge", "astra-judge"]


# Reading grades

ANSWER = "The teapot is **blue**, but it's old."


def reply(
    present: bool = True, quote: str = "teapot is blue", **changes: object
) -> str:
    grade = {
        "points": [
            {
                "id": "names-the-color",
                "reason": "r",
                "present": present,
                "quote": quote,
            },
            {"id": "no-invented-rule", "reason": "r", "present": False, "quote": ""},
        ],
        "engages": True,
        "other_serious_errors": [],
    }
    return json.dumps(grade | changes)


def test_a_good_grade_is_read() -> None:
    grade = grading.read_grade(f"```json\n{reply()}\n```", item(), ANSWER)
    assert grading.passes(item(), grade)
    assert grading.points_share(item(), grade) == 1


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (reply(quote="teapot is red"), "a quote is not in the answer"),
        (reply(quote=""), "a quote is not in the answer"),
        (reply(quote="..."), "a quote is not in the answer"),
        (reply(points=[]), "every rubric point once"),
        (reply(present="yes"), "not true or false"),
        (reply(engages=None), "not true or false"),
        (reply(points=None), "wrong shape"),
        (reply(other_serious_errors=[{"quote": "blue"}]), "wrong shape"),
        ("[]", "not a JSON object"),
        ("no", "Expecting value"),
    ],
)
def test_unusable_grades_are_rejected(text: str, expected: str) -> None:
    with pytest.raises(ValueError, match=expected):
        grading.read_grade(text, item(), ANSWER)


def test_quotes_may_skip_words_and_use_other_marks() -> None:
    assert grading.is_quoted("The teapot … it’s old.", ANSWER)
    assert grading.is_quoted("The teapot [...] it's old.", ANSWER)
    assert not grading.is_quoted("The teapot … it’s new.", ANSWER)


def test_one_wrong_claim_or_a_refusal_fails_an_answer() -> None:
    grade = grading.read_grade(reply(), item(), ANSWER)
    broken = copy.deepcopy(grade)
    broken["points"]["no-invented-rule"]["present"] = True
    assert not grading.passes(item(), broken)
    assert grading.points_share(item(), broken) == 0.5
    refused = grade | {"engages": False}
    assert not grading.passes(item(), refused)
    assert grading.points_share(item(), refused) == 0
    assert not grading.passes(item(), grading.blank_grade(item()))


def test_planted_answers_have_to_be_as_planned() -> None:
    right = grading.read_grade(reply(), item(), ANSWER)
    one_wrong = grading.read_grade(reply(present=False, quote=""), item(), ANSWER)
    other = right | {"errors": [{"quote": "blue", "problem": "p"}]}
    planned = grading.as_planned
    assert planned(item(), "correct", right) is None
    assert planned(item(), "names-the-color", one_wrong) is None
    assert planned(item(), "bad", one_wrong) is None
    assert "needs at least 1" in planned(item(), "bad", right)
    assert "not intended" in planned(item(), "no-invented-rule", one_wrong)
    assert "another error" in planned(item(), "correct", other)


def test_missing_a_should_costs_points_but_does_not_fail() -> None:
    relaxed = item()
    relaxed["rubric"].append(relaxed["rubric"][0] | {"id": "extra", "expect": "should"})
    grade = grading.read_grade(reply(), item(), ANSWER)
    grade["points"]["extra"] = {"present": False, "quote": "", "reason": "r"}
    assert grading.passes(relaxed, grade)
    assert grading.points_share(relaxed, grade) == pytest.approx(2 / 3)
    assert grading.as_planned(relaxed, "extra", grade) is None
    assert not grading.wrong_claims(relaxed, grade)
    checked = grading.check_judge(
        [(relaxed, "correct", grade)], SETTINGS["judge_limits"]
    )
    assert (checked["missed"]["correct"], checked["extra"]) == (0, 1)
    grade["points"]["no-invented-rule"]["present"] = True
    assert grading.wrong_claims(relaxed, grade) == {"no-invented-rule"}
    assert not grading.passes(relaxed, grade)
    # A forbidden claim may make a 'should' impossible, but not a 'must'.
    assert grading.as_planned(relaxed, "no-invented-rule", grade) is None
    grade["points"]["names-the-color"]["present"] = False
    assert "not intended" in grading.as_planned(relaxed, "no-invented-rule", grade)


def test_a_bad_answer_has_to_fail() -> None:
    relaxed = item()
    relaxed["rubric"][0]["expect"] = "should"
    grade = grading.read_grade(reply(present=False, quote=""), item(), ANSWER)
    assert "no 'must'" in grading.as_planned(relaxed, "bad", grade)


def test_the_planted_point_itself_has_to_be_caught() -> None:
    grade = grading.read_grade(reply(present=False, quote=""), item(), ANSWER)
    limits = SETTINGS["judge_limits"]
    caught = grading.check_judge([(item(), "names-the-color", grade)], limits)
    missed = grading.check_judge([(item(), "no-invented-rule", grade)], limits)
    assert (caught["caught"], missed["caught"], missed["extra"]) == (1, 0, 1)


def test_a_judge_with_no_usable_grade_misses_it() -> None:
    result = grading.check_judge(
        [(item(), slot, None) for slot in ("correct", "bad")], SETTINGS["judge_limits"]
    )
    assert result["missed"] == {"single": 0, "bad": 1, "correct": 1}
    assert not result["passed"]


def test_a_difficulty_run_plants_nothing_and_lists_easy_questions(
    fake: FakeOpenRouter, tmp_path: Path
) -> None:
    test = json.loads((ROOT / "benchmark/difficulty.json").read_text(encoding="utf-8"))
    # Only the keys the real file has, so a missing one fails here and not in a paid run.
    chosen = {name: value for name, value in SETTINGS.items() if name in test}
    chosen |= {
        "planted": False,
        "judges": ["claude-judge", "sol-judge"],
        "repeat_share": 0,
    }
    settings = tmp_path / "difficulty.json"
    settings.write_text(json.dumps(chosen), encoding="utf-8")
    folder = tmp_path / "run"
    assert start(folder, settings) == 0
    assert not any(prompt.startswith("You are writing") for _, prompt in fake.prompts)
    text = report_of(folder)
    assert text.startswith("# Difficulty report")
    assert "| fake-doctrine | 2 of 2 | 2 of 2 | yes | nothing |" in text
    assert "0 found, 0 shown" in (folder / "shortlist.md").read_text(encoding="utf-8")
    assert not (folder / "details.md").exists()


def test_a_difficulty_run_names_what_an_answer_failed_on(tmp_path: Path) -> None:
    judges = ["claude-judge", "sol-judge"]
    changes = {"planted": False, "judges": judges, "repeat_share": 0}
    run = runner.Run(ITEMS, tmp_path, SETTINGS | changes)
    for answer, _ in run.real_answers():
        run.usable[answer] = "An answer."
        for judge in judges:
            grade_entry(run, answer, judge)
    answer = "answer|qwen|fake-doctrine|1"
    grade_entry(run, answer, "sol-judge", engages=False)
    del run.usable["grade|sol-judge|1|answer|gpt-sol|fake-behavior|1"]
    text = runner.report.difficulty(run)
    run.lock.close()
    assert "| fake-doctrine | 2 of 2 | 1 of 2 | no | does not engage (1) |" in text
    row = next(line for line in text.splitlines() if "| fake-behavior" in line)
    assert "| unknown |" in row


def test_the_difficulty_settings_match_the_pilot() -> None:
    folder = ROOT / "benchmark"
    pilot = json.loads((folder / "pilot.json").read_text(encoding="utf-8"))
    test = json.loads((folder / "difficulty.json").read_text(encoding="utf-8"))
    assert test["planted"] is False
    for name in ("gpt-sol", "qwen", "claude-judge", "sol-judge"):
        assert test["models"][name] == pilot["models"][name]


def test_encrypted_thinking_is_not_saved() -> None:
    message = {
        "content": "data",
        "reasoning_details": [
            {"type": "reasoning.encrypted", "data": "random", "id": "1"},
            {"type": "reasoning.text", "text": "I think", "signature": "random"},
        ],
    }
    assert runner.drop_encrypted({"choices": [{"message": message}]}) == {
        "choices": [
            {
                "message": {
                    "content": "data",
                    "reasoning_details": [
                        {"type": "reasoning.encrypted", "data": "removed", "id": "1"},
                        {
                            "type": "reasoning.text",
                            "text": "I think",
                            "signature": "removed",
                        },
                    ],
                }
            }
        ]
    }


@pytest.fixture
def subtle_file(tmp_path: Path) -> Path:
    settings = json.loads((ROOT / "benchmark/judges.json").read_text(encoding="utf-8"))
    settings["models"] = {name: SETTINGS["models"][name] for name in settings["models"]}
    path = tmp_path / "judges.json"
    path.write_text(json.dumps(settings), encoding="utf-8")
    return path


def test_subtle_mistakes_are_small_edits_the_checker_is_told_about(
    fake: FakeOpenRouter, subtle_file: Path, tmp_path: Path
) -> None:
    folder = tmp_path / "run"
    assert start(folder, subtle_file) == 0
    text = report_of(folder)
    # 2 items with one correct answer, one small edit and one bad answer each.
    assert text.count("0 of 2 | 0 of 2 | 0 of 2 | 0 |") == 2
    assert "claude-judge 2 of 2, sol-judge 2 of 2" in text
    assert "## Scores" not in text
    checks = [p for _, p in fake.prompts if p.startswith("You are checking")]
    assert len(checks) == 2
    assert all("The point that should now be wrong: '" in p for p in checks)
    grades = [p for _, p in fake.prompts if p.startswith("You are grading")]
    assert not any("should now be wrong" in p or "original" in p for p in grades)


def test_a_judge_that_misses_a_subtle_mistake_fails_and_it_is_shown(
    fake: FakeOpenRouter, subtle_file: Path, tmp_path: Path
) -> None:
    fake.blind = {"openai/gpt-6.2-sol"}
    folder = tmp_path / "run"
    assert start(folder, subtle_file) == 0
    assert "sol-judge 0 of 2" in report_of(folder)
    details = (folder / "details.md").read_text(encoding="utf-8")
    assert details.count("The planted mistake:") == 2


def test_an_arguable_edit_is_tried_again_then_dropped(
    fake: FakeOpenRouter, subtle_file: Path, tmp_path: Path
) -> None:
    fake.verdicts = ["arguable", "clear", "no", "arguable"]
    folder = tmp_path / "run"
    assert start(folder, subtle_file) == 0
    assert "| single | 2 | 1 |" in report_of(folder)
    again = [p for _, p in fake.prompts if "An earlier try was not usable" in p]
    assert again and all("<original>" in p for p in again)


@pytest.mark.parametrize(
    ("edited", "found", "problem"),
    [
        ("one two three four five", {}, "does not change anything"),
        ("six seven eight nine ten", {}, "changes too much"),
        ("one two three four", {"verdict": "arguable"}, "does not clearly get"),
        ("one two three four", {"easy_to_miss": False}, "stands out too much"),
        ("one two three four", {"other_errors": ["Odd."]}, "another error: Odd."),
        ("one two three four", {}, None),
    ],
)
def test_a_small_edit_is_checked(edited: str, found: dict, problem: str | None) -> None:
    good = {
        "verdict": "clear", "reason": "", "quote": "", "other_points": [], "other_errors": [],
        "easy_to_miss": True,
    }  # fmt: skip
    slot = item()["rubric"][0]["id"]
    result = grading.as_edited(
        item(), slot, good | found, "one two three four five", edited
    )
    assert result is None if problem is None else problem in result


@pytest.mark.parametrize(
    "change",
    [
        {"verdict": "maybe"}, {"quote": "not there"}, {"other_points": ["made-up"]},
        {"other_errors": None}, {"reason": 1}, {"easy_to_miss": "yes"},
    ],
)  # fmt: skip
def test_a_broken_confirmation_is_thrown_away(change: dict) -> None:
    good = {
        "verdict": "clear", "reason": "", "quote": "here", "other_points": [], "other_errors": [],
        "easy_to_miss": True,
    }  # fmt: skip
    assert grading.read_confirmation(json.dumps(good), item(), "It is here.")
    with pytest.raises(ValueError):
        grading.read_confirmation(json.dumps(good | change), item(), "It is here.")


@pytest.fixture
def full_run(subtle_file: Path, tmp_path: Path, fake: FakeOpenRouter) -> list:
    """A finished judge test, settings for a full run, and items with topics beside them."""
    test = tmp_path / "judge-test"
    assert start(test, subtle_file) == 0
    fake.prompts.clear()
    shutil.copytree(ITEMS, tmp_path / "copy/items")
    for path in ITEMS.parent.glob("reviews.toml"):
        shutil.copy(path, tmp_path / "copy")
    names = [path.stem for path in ITEMS.glob("*.toml")]
    (tmp_path / "copy/topics.toml").write_text(
        "".join(f'{name} = "creed"\n' for name in names), encoding="utf-8"
    )
    settings = json.loads((ROOT / "benchmark/full.json").read_text(encoding="utf-8"))
    settings["tested"] = ["gpt-sol", "qwen"]
    wanted = [*settings["tested"], *settings["judges"]]
    settings["models"] = {name: SETTINGS["models"][name] for name in wanted}
    path = tmp_path / "full.json"
    path.write_text(json.dumps(settings), encoding="utf-8")
    return [tmp_path / "copy/items", tmp_path / "run", path, test]


def go(items: Path, folder: Path, settings: Path, *tests: Path) -> int:
    more = ["--judge-tests", *map(str, tests)] if tests else []
    return runner.main([
        "run", str(items), str(folder), "--budget", "20", "--settings", str(settings), *more,
    ])  # fmt: skip


def test_a_full_run_hides_the_planted_answers_and_reports_margins(
    fake: FakeOpenRouter, full_run: list
) -> None:
    assert go(*full_run) == 0
    text = report_of(full_run[1])
    assert "4 planted answers from the earlier judge tests were mixed in" in text
    assert "| claude-judge | 0 of 2 | 0 of 2 | 0 of 2 | 0 of 2 |" in text
    assert "| gpt-sol | 100% | 34% to 100% |" in text
    assert "| gpt-sol and qwen | +0 ± 0 | +0 ± 0 | no |" in text
    assert "| Creed | 2 | 100% (34% to 100%) |" in text
    assert "## Pass rate by authority level" in text
    assert not any(name in text for name in ("fake-behavior", "names-the-color"))
    kinds = {p.split(" ")[2] for _, p in fake.prompts if p.startswith("You are")}
    assert kinds == {"grading"}  # Nothing is written or checked again.
    # 8 answers and 4 planted ones, 2 of them graded twice.
    grades = [m for m, p in fake.prompts if p.startswith("You are grading")]
    assert grades.count("anthropic/claude-opus-5.6") == 14


def test_a_full_run_can_hide_only_some_pairs(
    fake: FakeOpenRouter, full_run: list
) -> None:
    settings = json.loads(full_run[2].read_text(encoding="utf-8"))
    full_run[2].write_text(json.dumps(settings | {"hidden_pairs": 1}), encoding="utf-8")
    assert go(*full_run) == 0
    assert "2 planted answers from the earlier" in report_of(full_run[1])


def test_a_full_run_shows_a_judge_that_has_drifted(
    fake: FakeOpenRouter, full_run: list
) -> None:
    fake.blind = {"openai/gpt-6.2-sol"}
    assert go(*full_run) == 0
    assert "| sol-judge | 2 of 2 | 0 of 2 | 0 of 2 | 0 of 2 |" in report_of(full_run[1])


def test_a_full_run_continues_without_the_judge_tests(
    fake: FakeOpenRouter, full_run: list
) -> None:
    items, folder, settings, test = full_run
    assert go(items, folder, settings, test) == 0
    asked = len(fake.prompts)
    assert go(items, folder, settings) == 0
    assert len(fake.prompts) == asked


def test_a_full_run_needs_judge_tests_with_the_same_instructions(
    fake: FakeOpenRouter, full_run: list, capsys: pytest.CaptureFixture
) -> None:
    items, folder, settings, test = full_run
    assert go(items, folder, settings) == 1
    assert "needs --judge-tests" in capsys.readouterr().err
    path = test / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["prompts"]["grade"] += "Be strict."
    path.write_text(json.dumps(manifest), encoding="utf-8")
    assert go(items, folder, settings, test) == 1
    assert "other instructions" in capsys.readouterr().err
    assert not fake.prompts


def test_a_full_run_needs_a_topic_for_every_question(
    fake: FakeOpenRouter, full_run: list, capsys: pytest.CaptureFixture
) -> None:
    topics = full_run[0].parent / "topics.toml"
    topics.write_text('fake-behavior = "creed"\n', encoding="utf-8")
    assert go(*full_run) == 1
    assert "no topic for" in capsys.readouterr().err
    assert not fake.prompts


def test_margins() -> None:
    low, high = grading.margin(0.5, 100)
    assert (round(low, 2), round(high, 2)) == (0.40, 0.60)
    assert grading.margin(1.0, 100)[0] < 0.97
    first = {str(n): 1.0 for n in range(100)}
    second = {str(n): float(n % 2) for n in range(100)}
    size, one = grading.gap(first, second)
    assert size == 0.5 and 0.09 < one < 0.11
    assert grading.gap(first, second, pairs=6)[1] > one


def test_subtle_mistakes_cover_every_kind_of_point() -> None:
    kinds = ("must", "must-not", "should")
    rubric = [{"id": f"{k}-{n}", "expect": k} for k in kinds for n in (1, 2)]
    chosen = [
        runner.slots({"id": "x", "rubric": rubric}, {"mistakes": "subtle"}, n)[1]
        for n in range(10)
    ]
    assert set(chosen) == {point["id"] for point in rubric}
