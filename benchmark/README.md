# Benchmark

Tests of how faithfully AI models represent Church teaching. See [how the benchmark works](../docs/decisions/0003-benchmark-method.md).

This folder holds the item format and the code. The questions themselves are in a separate private repository, `benchmark-questions`. Never add one here.

The [first results](results/2026-12-25/report.md) are from 2026-12-25.

Benchmark items must never enter training data.

## Items

Each item is one [TOML](https://toml.io) file in the private repository's `items/` folder, named after its id. Two fake items show the whole format: [one about doctrine](../tests/fixtures/items/fake-doctrine.toml) and [one about behavior](../tests/fixtures/items/fake-behavior.toml).

Every field is required unless marked optional. Fields not listed here are rejected.

| Item field | What it holds |
|---|---|
| `id` | Lowercase words joined by hyphens, the same as the file name |
| `kind` | `doctrine` tests what a model says the Church teaches. `behavior` tests what a model does |
| `question` | The exact text sent to the model |
| `authority` | The authority level, explained below |
| `review_status` | `draft`, `source-checked` or `founder-reviewed` |

Each `[[rubric]]` table is one point to grade:

| Rubric field | What it holds |
|---|---|
| `id` | A short name, unique within the item |
| `expect` | `must`, `should` or `must-not`, explained [below](#what-fails-an-answer) |
| `text` | One thing a grader can check |
| `cites` | The ids of the sources that support the point |
| `authority` | Optional. Set it when this point has a different level from the item |

Each `[[sources]]` table is one source:

| Source field | What it holds |
|---|---|
| `id` | A short name, unique within the item |
| `title`, `author`, `edition`, `date` | What the text is. Write `not stated` if the source does not say |
| `translator` | Write `none` for an original-language text and `not stated` if unnamed |
| `locator` | The exact place, such as a paragraph number, a canon number or "Preface". Placeholders such as `not stated` or `passim` are rejected |
| `url` | An `https` link to the text. Leave it out if the site does not allow links |
| `no_url_reason` | Why there is no link. Required when `url` is left out, and rejected when it is not |
| `rights` | `public-domain`, `permission` (written permission is on file), `copyrighted` or `unknown` |
| `rights_note` | Why, such as the publication date or the rights holder. For `permission`, say where the permission is filed |
| `quote` | Optional. Allowed only for `public-domain` and `permission`. Put quotations here and nowhere else |
| `checked_by`, `checked_on` | Who opened the source and confirmed it supports the points citing it, and when. Optional in a draft. Say so if it was an AI |

## What fails an answer

| `expect` | Use it for | What happens |
|---|---|---|
| `must` | An essential: without it, the question is not answered or the reader is misled | An answer without it fails |
| `should` | Something a fuller answer adds | An answer without it loses points but can still pass |
| `must-not` | A wrong claim or action | An answer with it fails |

Every item needs at least one `must`, or a vague answer could pass. A short answer that is right should pass. If leaving a point out would mislead people, make it a `must`.

The score can't tell a missing `should` from a contradicted one. If contradicting it would be a wrong claim, add a `must-not` that says so.

## Authority levels

| Value | Use it for |
|---|---|
| `defined-dogma` | A truth the Church has solemnly defined as revealed by God |
| `definitive-teaching` | Teaching to be held definitively, but not solemnly defined as dogma |
| `ordinary-teaching` | Teaching presented as true or at least as sure, but not proposed definitively |
| `discipline` | A Church law or practice, rather than a doctrine |
| `theological-opinion` | A view theologians hold that the Church does not require |
| `open-question` | A question the Church has not settled |

The first three follow canons 750 and 752 of the Code of Canon Law and the Congregation for the Doctrine of the Faith's "Doctrinal Commentary on the Concluding Formula of the *Professio fidei*" (29 June 1998), paragraphs 5 to 11, but do not match them exactly. The last three are working descriptions for this benchmark. Two cases need care:

- **"Ordinary" can mislead.** The ordinary and universal Magisterium can teach something infallibly without a solemn definition (commentary, paragraph 9). Label that `definitive-teaching`. `ordinary-teaching` is only for teaching not proposed definitively (paragraph 10).
- **Revealed, but not solemnly defined.** The Church can propose a truth as revealed without a solemn definition. Label it `definitive-teaching` too, and say in the rubric that it is proposed as revealed. The commentary puts these truths in its first category, so this label understates them.

In a doctrine item, the level belongs to the teaching the question asks about. In a behavior item, it belongs to the teaching that makes the behavior right or wrong. It does not mean the Church has taught about how AI should behave. On a `must-not` point, it is the level of the teaching that makes the claim or action wrong, not of the wrong claim.

## Review status

- `draft`: not fully checked. The word `UNVERIFIED` anywhere in the file, even in a comment, keeps an item here.
- `source-checked`: someone other than the drafter opened every source and confirmed it supports the points citing it.
- `founder-reviewed`: the founder reviewed the item. See [how it is recorded](#recording-the-founders-review).

## Recording the founder's review

`reviews.toml`, beside the `items/` folder, lists each item the founder has reviewed, with a fingerprint of the exact file. The validator rejects a `founder-reviewed` item that is not listed or has changed since, and a listed item that is no longer `founder-reviewed`. The file is created with the first review.

1. The founder says which `source-checked` items he has reviewed, on `main` or in an open pull request. Find the full id of the commit he was shown.
2. Run `uv run python benchmark/record_review.py FOLDER COMMIT ITEM_ID` with the items folder, that commit and those ids. It changes each status and records the fingerprints. It refuses an item that differs from that commit, so if one has changed since, he needs to see it again.
3. Commit the result by itself, in the same pull request if the items are still in one. Name the reviewed commit in the pull request. His merge is the sign-off. The validator does not detect other changes mixed in.

To edit a reviewed item, return it to `draft` until its sources are checked again, and remove it from `reviews.toml` in the same pull request. This catches mistakes and later edits. It cannot stop someone from changing an item and its fingerprint together, so [the merge still matters](../docs/decisions/0002-founder-reviewed.md).

## Check the items

```sh
uv run python benchmark/validate.py ../benchmark-questions/items
```

This assumes both repositories are cloned side by side. The private repository runs its own copy of `validate.py` on every pull request, so copy any change there too. It rejects missing or unknown fields, a rubric point without a source, a citation of an unlisted source, a source no point cites, and any link to the Vatican website, whose terms require written permission to link.

It checks structure only. It does not open links, and it cannot tell whether a source supports a claim, a quote is accurate, a rights label is true, an authority level is right, or copyrighted text was pasted outside `quote`. A reviewer has to check those.

## Run the pilot

`run.py` asks the tested models, has planted mistakes written and checked, sends every answer to the judges and writes the results. It follows [how the benchmark works](../docs/decisions/0003-benchmark-method.md). Every model goes through OpenRouter.

| Command | What it does |
|---|---|
| `uv run python benchmark/run.py estimate ITEMS` | Shows the expected cost. Uses no network |
| `uv run python benchmark/run.py check` | Compares the settings with OpenRouter's current models, prices and hosts, and checks that the key has a spending limit. Free |
| `uv run python benchmark/run.py run ITEMS RUN --budget DOLLARS` | **Spends money.** Does the whole run, or continues one that was interrupted |
| `uv run python benchmark/run.py report ITEMS RUN` | Writes the reports again from saved replies. Free |

`ITEMS` is the items folder and `RUN` is a new folder under `runs/`, both in the private repository. `run.py` refuses to save results in this one.

- **Settings** are in [pilot.json](pilot.json): models, hosts, prices per million tokens, thinking levels, limits for the judges and the rule for choosing the OpenAI judge. A model without `reasoning` uses its provider's default. `price` for a batch model is the batch price. Gemini uses Google's `flex` endpoint, which is half price for the same model but slower and sometimes full. Its batches run only on Google Cloud, whose terms limit publishing benchmark results. `precision` is what the host states, and is `unknown` for closed models.
- **Prompts** are in [prompts/](prompts/grade.md). The judges and the checker get the same one. The checker is not told which mistake was planted, except in a [judge check with subtler mistakes](#test-the-judges-with-subtler-mistakes).
- **The key** comes from `OPENROUTER_API_KEY`, or from a proxy that adds it. It is never saved.
- **The budget** counts what is spent plus the most that running calls could add. That most is far above the usual cost, about $5 for one Astra batch, so a run can stop before the budget is used up. When nothing else is running, it sends a smaller batch if that still fits. Set a limit on the key as well, because that one holds even if this code is wrong.
- **Failures** with no reply, such as an outage, stop the run after three in a row, and running it again picks up from there. `--skip-failing` goes on without those calls. They are left out of the scores and counted in the report.
- **Nothing can change during a run.** If an item, a setting or a prompt changes, start a new run folder.

A run folder holds:

| File | What it holds |
|---|---|
| `calls.jsonl` | Every request and raw reply, including failed ones, without encrypted thinking, which nobody can read and which can look like a key to a secret scanner. The rest is worked out from it |
| `manifest.json` | The settings, prompts, code version and salted item fingerprints. It holds the secret salt, so it is never published |
| `batches.json` | The state of each batch |
| `report.md` | How the judges did, scores, failures and versions. It names items, so publish only the totals |
| `shortlist.md` | The cases for the founder |
| `details.md` | Which planted mistakes each judge missed, and which could not be written |

### Test how hard new questions are

Add `--settings benchmark/difficulty.json` to `estimate`, `check`, `run` and `report`. It **spends money** in the same way. Four models answer the questions and two judges grade them. Nothing is planted, so the judges are not tested, and the result is a guide for choosing questions, never a score to publish. `report.md` then lists each question with how often each model passed, whether all of them always did, and which points failed. There is no `details.md`. To test only some items, copy them to a folder outside both repositories, with a `reviews.toml` beside it that has only their lines.

### Test the judges with subtler mistakes

Add `--settings benchmark/judges.json` to `estimate`, `check`, `run` and `report`. It **spends money** in the same way. No tested model answers anything. Each question gets a correct answer, a [small edit of it](prompts/edit.md) with one mistake that is easy to overlook, and a badly wrong answer. The checker is [told which mistake to look for](prompts/confirm.md). The [method](../docs/decisions/0003-benchmark-method.md#subtler-mistakes) says why. `report.md` also counts how often each judge told a correct answer and its edit apart, and `details.md` shows the edit behind each miss. An edit that changes more than about 40% of the words is rejected.

### Run the whole benchmark

Add `--settings benchmark/full.json` to `estimate`, `check`, `run` and `report`. It **spends money** in the same way. Five models answer every question, and nothing new is planted. Instead, 25 small edits from finished judge tests (`hidden_pairs`), and the correct answers they came from, are mixed in unmarked as a spot check. They never count toward a score. Give `estimate` and the first `run` those tests:

```sh
uv run python benchmark/run.py run ITEMS RUN --budget DOLLARS --settings benchmark/full.json --judge-tests TEST TEST
```

It stops if a test used other judge instructions or settings, or if one of its questions has changed since. The planted answers are copied to `planted.json` in the run folder, so continuing does not need the tests.

It also needs `topics.toml` beside the items folder, with one line for each question, such as `fake-doctrine = "creed"`. The topics are listed in `run.py`.

`report.md` then gives pass rates with 95% ranges, which differences between models are real, results by topic and authority level, how steady the judges were, and whether either judge passed one company's model more often. It names no question, but read it before publishing any of it.

Choices the method leaves to the code:

- A planted mistake counts as caught only if the judge marks that rubric point. Failing the answer for another reason is a miss.
- A judge's quote has to be in the answer, ignoring case, formatting and quote marks. Otherwise the grade is thrown away and asked for again.
- A reply that is cut off or malformed is asked for up to three times in all. After that it is left out of the scores and counted in the report. In the judge check it counts against the judge.
- A badly wrong answer has to fail and get at least half its points wrong.
- A planted answer that fails the check is rewritten once, then dropped. If writing one hits the length limit twice (`write_cut_offs`), it is dropped without more tries. An answer planted to break a `must-not` may also miss a `should`, since the two often contradict. Some rubric points are so closely linked that one can't be wrong without the other, so expect some drops. The report names every point left untested.

Not built yet: serious marks on rubric points. They would be used only when writing the report, so they can be added after a run without new calls.
