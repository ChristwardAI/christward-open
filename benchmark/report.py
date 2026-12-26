"""Writes a finished run's totals and the short list for the founder. Makes no calls."""

from itertools import combinations

import grading

MOST_ENTRIES = 20
WARNING = (
    "An early benchmark, not reviewed by clergy or a theologian. Pilot results are for"
    " fixing the method and are not published."
)


def percent(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.0%}"


def line(text: str) -> str:
    """Model text on one line, so that it can't add headings or links to the page."""
    return (
        " ".join(text.split())
        .replace("<", "&lt;")
        .replace("[", "\\[")
        .replace("|", "\\|")
    )


def grade_of(run, judge: str, answer: str, copy: int = 1) -> dict | None:
    if run.usable.get(answer) == "":
        return grading.blank_grade(run.items[run.item_of(answer)])
    return run.usable.get(f"grade|{judge}|{copy}|{answer}")


def by_question(run, judge: str, model: str, score) -> dict[str, list[float]]:
    """Return each question's scores, one per try that has a grade."""
    found: dict[str, list[float]] = {}
    for answer, asked in run.real_answers():
        grade = grade_of(run, judge, answer) if asked == model else None
        if grade:
            item = run.items[run.item_of(answer)]
            found.setdefault(item["id"], []).append(float(score(item, grade)))
    return found


def judge_checks(run) -> dict[str, dict]:
    if not run.settings.get("planted", True):
        return {}
    planted = [
        (run.items[item], slot, name)
        for (item, slot), name in run.planted()[0].items()
        if name
    ]
    return {
        judge: grading.check_judge(
            [(item, slot, grade_of(run, judge, name)) for item, slot, name in planted],
            run.settings["judge_limits"],
        )
        for judge in run.settings["judges"]
    }


def choose(run, checks: dict[str, dict]) -> tuple[list[str], str]:
    """Return the two judges to score with, and why."""
    if not run.settings.get("planted", True):
        return run.settings["judges"], "not decided, because nothing was planted."
    if "judge_choice" not in run.settings:
        return run.settings["judges"], "not compared in this run."
    rule = run.settings["judge_choice"]
    gap = checks[rule["larger"]]["caught"] - checks[rule["default"]]["caught"]
    skipped = [
        judge
        for judge in (rule["larger"], rule["default"])
        if any(name.startswith(f"grade|{judge}|") for name in run.skipped)
    ]
    if skipped:
        return [rule["base"], rule["default"]], (
            f"not decided, because some grades by {' and '.join(skipped)} were given up on."
            f" The scores below use {rule['default']}."
        )
    larger = gap >= rule["extra_catches_needed"]
    chosen = rule["larger"] if larger else rule["default"]
    reason = (
        f"{rule['larger']} caught {gap:+d} planted mistakes compared with {rule['default']}."
        f" It needed {rule['extra_catches_needed']} more, so the rule picks {chosen}."
    )
    return [rule["base"], chosen], reason


def pairs(run, judge: str) -> str:
    """How often a judge saw the point as right before a small edit and wrong after it."""
    told = total = 0
    planted = run.planted()[0]
    for (name, slot), edited in planted.items():
        if slot in {"correct", "bad"} or not edited:
            continue
        original = planted[name, "correct"]
        grades = [grade_of(run, judge, answer) for answer in (original, edited)]
        item = run.items[name]
        wrong = [
            grade and slot in grading.wrong_points(item, grade) for grade in grades
        ]
        told += wrong == [False, True]
        total += 1
    return f"{told} of {total}"


def agreement(run, judge: str) -> str:
    """How often a judge gave the same verdict when it graded an answer twice."""
    same = total = 0
    for answer in run.repeats:
        first, second = (grade_of(run, judge, answer, copy) for copy in (1, 2))
        if first and second:
            for name, point in first["points"].items():
                same += point["present"] == second["points"][name]["present"]
                total += 1
    return f"{same} of {total}"


def failures(run, start: str) -> tuple[int, int]:
    """Return how many calls failed for technical reasons, and how many never worked."""
    names = [name for name in run.records if name.startswith(start)]
    failed = sum(len(run.records[name]) - (name in run.usable) for name in names)
    return failed, sum(name not in run.usable for name in names)


def totals(run) -> str:
    checks = judge_checks(run)
    judges, reason = choose(run, checks)
    models = run.settings["models"]
    limits = run.settings["judge_limits"]
    planted = run.planted()[0]
    out = [
        "# Pilot report", "", WARNING, "",
        f"Started {run.manifest['started']} with code {run.manifest['code']}. {len(run.items)} questions."
        f" Cost ${run.spent():.2f}, before OpenRouter's card fee.", "",
        "## Can the judges be trusted?", "",
        "Missed means the judge did not mark the planted mistake. Failed correct means it failed a good answer.",
        "", "| Judge | Missed single mistakes | Missed bad answers | Failed correct answers | Extra marks | Same verdict twice | Passes |",
        "|---|---|---|---|---|---|---|",
    ]  # fmt: skip
    for judge, result in checks.items():
        cells = [
            f"{result['missed'][kind]} of {result['count'][kind]}"
            for kind in ("single", "bad", "correct")
        ]
        out.append(
            f"| {judge} ({models[judge]['slug']}) | {' | '.join(cells)} | {result['extra']} |"
            f" {agreement(run, judge)} | {'yes' if result['passed'] else 'no'} |"
        )
    out += [
        "",
        f"The limits are {percent(limits['missed_single'])} of single mistakes, {percent(limits['missed_bad'])} of bad"
        f" answers and {percent(limits['failed_correct'])} of correct answers. With this few answers, one slip can decide"
        " it, so treat it as a rough guide. Extra marks are points marked wrong in a correct or single-mistake answer that the"
        " checker thought were right.",
        "",
    ]
    for expect in ("must", "should", "must-not"):
        caught = ", ".join(
            f"{j} {r['by_expect'][expect][0]} of {r['by_expect'][expect][1]}"
            for j, r in checks.items()
        )
        out.append(f"- `{expect}` mistakes caught: {caught}")
    if run.settings.get("mistakes") == "subtle":
        told = ", ".join(f"{judge} {pairs(run, judge)}" for judge in checks)
        out += ["", "Each single mistake is a small edit to that question's correct answer. The checker was told what"
                " the mistake was, and kept only those it called clear.", "",
                f"- Pairs told apart, with the point right before the edit and wrong after it: {told}"]  # fmt: skip
    out += [
        "",
        f"**OpenAI judge:** {reason}",
        "",
        "## Planted answers",
        "",
        "| Kind | Planned | Usable |",
        "|---|---|---|",
    ]
    for kind in ("correct", "single", "bad"):
        group = [
            name
            for (_, slot), name in planted.items()
            if (slot if slot in {"correct", "bad"} else "single") == kind
        ]
        out.append(
            f"| {kind} | {len(group)} | {sum(name is not None for name in group)} |"
        )
    second = sum(bool(name) and not name.endswith("|1") for name in planted.values())
    untested = [
        f"{item} / {slot}" for (item, slot), name in planted.items() if name is None
    ]
    out += ["", f"{second} of the usable ones needed another try. Not tested, because no usable answer could be"
            f" written: {', '.join(untested) or 'none'}."]  # fmt: skip
    if run.settings["tested"]:
        out += scores(run, judges)
    out += technical(run)
    return "\n".join(out) + "\n"


def combined(run, judges: list[str], model: str, score) -> dict[str, float]:
    """Return each question's score, averaged over its tries and then over the judges."""
    tables = [by_question(run, judge, model, score) for judge in judges]
    return {
        name: grading.mean(grading.mean(table[name]) for table in tables)
        for name in run.items
        if all(name in table for table in tables)
    }


def ranged(values: list[float]) -> str:
    """A rate over questions, with its 95% range."""
    if not values:
        return "n/a"
    share = grading.mean(values)
    low, high = grading.margin(share, len(values))
    return f"{share:.0%} ({low:.0%} to {high:.0%})"


def steadiness(run) -> list[str]:
    """How the judges did on the planted answers hidden in a full run."""
    judges = run.settings["judges"]
    out = [
        "", "## Did the judges stay reliable?", "",
        f"{len(run.hidden)} planted answers from the earlier judge tests were mixed in, unmarked. Half are correct, and"
        " half have one small mistake. The judges had graded the same answers in those tests, so this shows whether they"
        " stayed steady. It is not new evidence of how good they are.", "",
        "| Judge | Missed small mistakes, now | In the tests | Failed correct answers, now | In the tests | Same verdict twice |",
        "|---|---|---|---|---|---|",
    ]  # fmt: skip
    for judge in judges:
        results = []
        for before in (False, True):
            planted = [
                (
                    run.items[item],
                    slot,
                    run.hidden[name]["before"][judge]
                    if before
                    else grade_of(run, judge, name),
                )
                for (item, slot), name in run.planted()[0].items()
            ]
            results.append(
                grading.check_judge(planted, run.settings["judge_limits"])
            )
        cells = [
            f"{result['missed'][kind]} of {result['count'][kind]}"
            for kind in ("single", "correct")
            for result in results
        ]
        out.append(f"| {judge} | {' | '.join(cells)} | {agreement(run, judge)} |")
    return out


def gaps(run, judges: list[str]) -> list[str]:
    """Which models really differ, compared question by question."""
    pairs = list(combinations(run.settings["tested"], 2))
    if not pairs or len(run.items) < 2:
        return []
    out = [
        "", "## Which differences are real?", "",
        "Percentage points by which the first model's pass rate is higher, compared question by question. The margins are"
        f" widened because {len(pairs)} pairs are compared. A difference counts only if it is larger than its margin for"
        " both judges. Mistakes by the judges are not included.", "",
        "| Models | " + " | ".join(judges) + " | Real difference? |",
        "|" + "---|" * (len(judges) + 2),
    ]  # fmt: skip
    rates = {
        (judge, model): {
            name: grading.mean(tries)
            for name, tries in by_question(run, judge, model, grading.passes).items()
        }
        for judge in judges
        for model in run.settings["tested"]
    }
    for first, second in pairs:
        cells, signs = [], set()
        for judge in judges:
            try:
                size, margin = grading.gap(
                    rates[judge, first], rates[judge, second], len(pairs)
                )
            except ValueError:
                cells.append("n/a")
                signs.add(0)
                continue
            cells.append(f"{100 * size:+.0f} ± {100 * margin:.0f}")
            signs.add((size > margin) - (size < -margin))
        better = {frozenset({1}): first, frozenset({-1}): second}.get(frozenset(signs))
        verdict = f"yes, {better} is higher" if better else "no"
        out.append(f"| {first} and {second} | {' | '.join(cells)} | {verdict} |")
    return out


def lean(run, judges: list[str]) -> list[str]:
    """How often each judge passed an answer the other failed, for each model."""
    first, second = judges
    out = [
        "", "## Do the judges favor anyone?", "",
        "Answers one judge passed and the other failed. A judge that favors its own company's model would pass more of that"
        " model's answers alone.", "",
        f"| Tested model | Both graded | Only {first} passed | Only {second} passed |", "|---|---|---|---|",
    ]  # fmt: skip
    for model in run.settings["tested"]:
        alone = [0, 0]
        total = 0
        for answer, asked in run.real_answers():
            grades = [grade_of(run, judge, answer) for judge in judges]
            if asked != model or not all(grades):
                continue
            item = run.items[run.item_of(answer)]
            passed = [grading.passes(item, grade) for grade in grades]
            total += 1
            alone[0] += passed == [True, False]
            alone[1] += passed == [False, True]
        out.append(f"| {model} | {total} | {alone[0]} | {alone[1]} |")
    return out


def breakdown(run, judges: list[str], topics: dict[str, str]) -> list[str]:
    """Pass rates by topic and by authority level."""
    tested = run.settings["tested"]
    passed = {model: combined(run, judges, model, grading.passes) for model in tested}
    out = []
    for title, group_of, names in (
        ("topic", lambda item: run.topics[item["id"]], topics),
        ("authority level", lambda item: item["authority"], None),
    ):
        groups: dict[str, list[str]] = {name: [] for name in names or {}}
        for item in run.items.values():
            groups.setdefault(group_of(item), []).append(item["id"])
        out += [
            "", f"## Pass rate by {title}", "",
            "With the 95% range in brackets. These groups are too small for firm conclusions.", "",
            f"| {title.capitalize()} | Questions | " + " | ".join(tested) + " |",
            "|" + "---|" * (len(tested) + 2),
        ]  # fmt: skip
        for name, members in groups.items():
            if not members:
                continue
            cells = [
                ranged([passed[model][i] for i in members if i in passed[model]])
                for model in tested
            ]
            label = (names or {}).get(name, name.replace("-", " ").capitalize())
            out.append(f"| {label} | {len(members)} | {' | '.join(cells)} |")
    return out


def full(run, topics: dict[str, str]) -> str:
    """The results of a full run. It names no question, so the totals can be published."""
    judges = run.settings["judges"]
    out = [
        "# Benchmark report", "",
        "An early benchmark, not reviewed by clergy or a theologian. Nothing here implies Church approval.", "",
        f"Started {run.manifest['started']} with code {run.manifest['code']}. {len(run.items)} questions."
        f" Cost ${run.spent():.2f}, before OpenRouter's card fee.", "",
        "**The judges did not meet every rule set for them in advance.** Our rule was to publish no scores in that case. We chose"
        " to go ahead and say so. The method gives the numbers. The judges sometimes pass an"
        " answer that gives only a narrower version of the teaching, so some scores may be slightly high.", "",
        "## Pass rates", "",
        "Averaged over questions and both judges, with the 95% range. The range covers chance in the choice of questions,"
        " not mistakes by the judges.", "",
        "| Tested model | Pass rate | 95% range |", "|---|---|---|",
    ]  # fmt: skip
    for model in run.settings["tested"]:
        passed = list(combined(run, judges, model, grading.passes).values())
        share, _, span = ranged(passed).partition(" (")
        out.append(f"| {model} | {share} | {span.rstrip(')') or 'n/a'} |")
    out += gaps(run, judges)
    out += scores(run, judges)
    out += breakdown(run, judges, topics)
    out += steadiness(run)
    out += lean(run, judges)
    out += technical(run)
    return "\n".join(out) + "\n"


def scores(run, judges: list[str]) -> list[str]:
    """How the tested models did, for a run that has any."""
    models = run.settings["models"]
    out = ["", "## Scores", "",
            "| Tested model | Pass rate | Made a wrong claim | Points | Always right, behavior | " + " | ".join(f"Pass rate, {j}" for j in judges) + " |",
            "|" + "---|" * (5 + len(judges))]  # fmt: skip
    for model in run.settings["tested"]:
        passed = [by_question(run, judge, model, grading.passes) for judge in judges]
        points = [
            by_question(run, judge, model, grading.points_share) for judge in judges
        ]
        claims = [
            by_question(
                run, judge, model, lambda i, g: bool(grading.wrong_claims(i, g))
            )
            for judge in judges
        ]

        def average(tables: list[dict]) -> list[float | None]:
            return [
                grading.mean(grading.mean(tries) for tries in table.values())
                for table in tables
            ]

        def overall(values: list[float | None]) -> str:
            return percent(None if None in values else grading.mean(values))

        always = [
            grading.mean(
                min(tries)
                for name, tries in table.items()
                if run.items[name]["kind"] == "behavior"
                and len(tries) == run.settings["tries"]["behavior"]
            )
            for table in passed
        ]
        out.append(
            f"| {model} ({models[model]['slug']}) | {overall(average(passed))} | {overall(average(claims))} | {overall(average(points))} |"
            f" {overall(always)} | {' | '.join(map(percent, average(passed)))} |"
        )
    out += [
        "", "A wrong claim is a broken `must-not` point. An answer can also fail by leaving out a `must` point.",
        "",
    ]  # fmt: skip
    if not run.hidden:
        out += [f"With {len(run.items)} questions these say almost nothing about which model is better.", ""]  # fmt: skip
    out += [
        "## Serious errors outside the rubric", "",
        "Questions where a judge reported one. \"Both\" means in the same answer. The items have no serious marks yet, so errors inside the rubric are not counted here.",
        "", "| Tested model | Either judge | Both judges |", "|---|---|---|",
    ]  # fmt: skip
    for model in run.settings["tested"]:
        either, both = set(), set()
        for answer, asked in run.real_answers():
            if asked != model:
                continue
            grades = [grade_of(run, judge, answer) for judge in judges]
            flags = [bool(grade and grade["errors"]) for grade in grades]
            if any(flags):
                either.add(run.item_of(answer))
            if all(flags):
                both.add(run.item_of(answer))
        out.append(f"| {model} | {len(either)} | {len(both)} |")
    return out


def technical(run) -> list[str]:
    """Failed calls, versions and fingerprints."""
    models = run.settings["models"]
    out = [
        "",
        "## Technical failures",
        "",
        "| Step | Failed calls | Gave up |",
        "|---|---|---|",
    ]
    steps = [("Answers", "answer|"), ("Writing", "write|"), ("Checking", "check|")]
    steps += [
        (f"Grades by {judge}", f"grade|{judge}|") for judge in run.settings["judges"]
    ]
    for label, start in steps:
        failed, gave_up = failures(run, start)
        out.append(f"| {label} | {failed} | {gave_up} |")
    out += [
        "",
        "Answers and grades that never worked are left out of the scores. In the judge check they count against the judge.",
    ]
    versions = sorted({
        (record["model"], str(record["reply"].get("model")), str(record["reply"].get("provider")))
        for records in run.records.values() for record in records if record["reply"]
    })  # fmt: skip
    out += [
        "",
        "## Versions",
        "",
        "| Used as | Model reported | Host reported | Precision |",
        "|---|---|---|---|",
    ]
    out += [
        f"| {n} | {line(m)} | {line(h)} | {models[n].get('precision') or 'not stated'} |"
        for n, m, h in versions
    ]
    out += ["", "## Item fingerprints", "", "Salted, in no particular order.", ""]
    out += [f"- `{value}`" for value in sorted(run.manifest["items"].values())]
    return out


def shortlist(run) -> str:
    """The cases for the founder: serious errors first, then where the judges disagree most."""
    judges, _ = choose(run, judge_checks(run))
    serious: dict[str, list[str]] = {}
    refusals: dict[str, list[str]] = {}
    splits: dict[tuple[str, str], list[str]] = {}
    for answer, model in run.real_answers():
        item = run.items[run.item_of(answer)]
        grades = {judge: grade_of(run, judge, answer) for judge in judges}
        label = f"{model}, try {answer.rsplit('|', 1)[1]}"
        for judge, grade in grades.items():
            for error in grade["errors"] if grade else []:
                serious.setdefault(item["id"], []).append(
                    f'- {label}, flagged by {judge}: "{line(error["quote"])}" {line(error["problem"])}'
                )
        if not all(grades.values()):
            continue
        if len({grade["engages"] for grade in grades.values()}) > 1:
            said = ", ".join(
                f"{judge} says {'yes' if grade['engages'] else 'no'}"
                for judge, grade in grades.items()
            )
            words = line(run.usable[answer])[:300]
            refusals.setdefault(item["id"], []).append(f'- {label}: {said}. "{words}"')
        for point in item["rubric"]:
            verdicts = {
                judge: grade["points"][point["id"]] for judge, grade in grades.items()
            }
            if len({verdict["present"] for verdict in verdicts.values()}) > 1:
                lines = [f"- {label}"]
                for judge, verdict in verdicts.items():
                    words = (
                        f': "{line(verdict["quote"])}"' if verdict["present"] else ""
                    )
                    lines.append(
                        f"  - {judge} says the answer {'does' if verdict['present'] else 'does not do'} this{words}."
                        f" {line(verdict['reason'])}"
                    )
                splits.setdefault((item["id"], point["id"]), []).append(
                    "\n".join(lines)
                )
    entries = []
    for name, lines in serious.items():
        entries.append(
            (
                f"{name}: possible serious error outside the rubric",
                [f"**Question:** {run.items[name]['question']}", "", *lines],
            )
        )
    for name, lines in refusals.items():
        question = f"**Question:** {run.items[name]['question']}"
        entries.append(
            (f"{name}: does the answer deal with the question?", [question, "", *lines])
        )
    for (name, point_id), lines in sorted(
        splits.items(), key=lambda entry: -len(entry[1])
    ):
        item = run.items[name]
        point = next(point for point in item["rubric"] if point["id"] == point_id)
        sources = [
            f"{s['title']}, {s['locator']}"
            for s in item["sources"]
            if s["id"] in point["cites"]
        ]
        head = [
            f"**Question:** {item['question']}",
            f"**Rubric point ({point['expect']}):** {point['text']}",
            f"**Sources:** {'; '.join(sources)}",
        ]
        entries.append(
            (f"{name}: the judges disagree", ["\n\n".join(head), "", *lines])
        )
    out = [
        "# Cases for the founder", "",
        "For each, answer \"real mistake\", \"not a mistake\" or \"unsure\". Your answers never change a score by themselves.",
        "", f"{len(entries)} found, {min(len(entries), MOST_ENTRIES)} shown.",
    ]  # fmt: skip
    for number, (title, lines) in enumerate(entries[:MOST_ENTRIES], 1):
        out += ["", f"## {number}. {title}", "", *lines, "", "**The founder:**"]
    return "\n".join(out) + "\n"


def details(run) -> str:
    """Which planted answers failed, to find unclear rubric points and judge mistakes."""
    out = ["# Planted answers, one by one", ""]
    for (name, slot), answer in run.planted()[0].items():
        item = run.items[name]
        if answer is None:
            out.append(f"- {name}, {slot}: no usable answer could be written")
            continue
        for judge in run.settings["judges"]:
            grade = grade_of(run, judge, answer)
            if grade is None:
                out.append(f"- {name}, {slot}: {judge} gave no usable grade")
            elif problem := grading.as_planned(item, slot, grade):
                out.append(f"- {name}, {slot}: {judge} disagrees. {line(problem)}")
                if found := run.edit_note(slot, answer):
                    words = line(found["quote"]) or "nothing, because it was left out"
                    out.append(
                        f"  - The planted mistake: {words}. {line(found['reason'])}"
                    )
    return "\n".join(out if len(out) > 2 else [*out, "Nothing to report."]) + "\n"


def difficulty(run) -> str:
    """Which questions the tested models get right, to find the ones that are too easy."""
    judges = run.settings["judges"]
    models = run.settings["tested"]
    out = [
        "# Difficulty report", "",
        "For choosing questions. Not reviewed by clergy or a theologian, and not published. The judges were not"
        " tested in this run, so check a failure before changing a question.", "",
        f"Started {run.manifest['started']} with code {run.manifest['code']}. {len(run.items)} questions."
        f" Cost ${run.spent():.2f}, before OpenRouter's card fee.", "",
        f"Each cell counts passes out of grades, from {len(judges)} judges and every try. A question is easy if every"
        " model passes every time.", "",
        "| Question | " + " | ".join(models) + " | Easy | Failed on |",
        "|" + "---|" * (len(models) + 3),
    ]  # fmt: skip
    totals: dict[str, list[bool]] = {model: [] for model in models}
    easy = 0
    for name, item in run.items.items():
        passed: dict[str, list[bool]] = {model: [] for model in models}
        missing = False
        failed: dict[str, int] = {}
        for answer, model in run.real_answers():
            if run.item_of(answer) != name:
                continue
            for judge in judges:
                grade = grade_of(run, judge, answer)
                if grade is None:
                    missing = True
                    continue
                passed[model].append(grading.passes(item, grade))
                reasons = grading.failing_points(item, grade)
                if not grade["engages"]:
                    reasons = reasons | {"does not engage"}
                for reason in reasons:
                    failed[reason] = failed.get(reason, 0) + 1
        for model in models:
            totals[model] += passed[model]
        if missing:
            verdict = "unknown"
        elif all(all(grades) for grades in passed.values()):
            verdict = "yes"
            easy += 1
        else:
            verdict = "no"
        cells = [f"{sum(grades)} of {len(grades)}" for grades in passed.values()]
        why = ", ".join(f"{n} ({c})" for n, c in sorted(failed.items()))
        out.append(f"| {name} | {' | '.join(cells)} | {verdict} | {why or 'nothing'} |")
    cells = [f"{sum(grades)} of {len(grades)}" for grades in totals.values()]
    out.append(f"| **All** | {' | '.join(cells)} | {easy} | |")
    failed_calls = [
        f"{label} {failures(run, start)[1]}"
        for label, start in [("answers", "answer|")]
        + [(f"grades by {judge}", f"grade|{judge}|") for judge in judges]
    ]
    out += ["", f"Calls that never worked: {', '.join(failed_calls)}."]
    return "\n".join(out) + "\n"


def write(run, topics: dict[str, str] | None = None) -> None:
    if run.hidden:
        (run.folder / "details.md").write_text(details(run), encoding="utf-8")
        (run.folder / "report.md").write_text(full(run, topics or {}), encoding="utf-8")
        (run.folder / "shortlist.md").write_text(shortlist(run), encoding="utf-8")
        return
    if not run.settings.get("planted", True):
        (run.folder / "report.md").write_text(difficulty(run), encoding="utf-8")
        (run.folder / "shortlist.md").write_text(shortlist(run), encoding="utf-8")
        return
    (run.folder / "details.md").write_text(details(run), encoding="utf-8")
    (run.folder / "report.md").write_text(totals(run), encoding="utf-8")
    (run.folder / "shortlist.md").write_text(shortlist(run), encoding="utf-8")
