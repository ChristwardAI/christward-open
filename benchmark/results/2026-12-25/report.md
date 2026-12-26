# Benchmark results, 25 December 2026

An early benchmark, not reviewed by clergy or a theologian. Nothing here implies Church approval.

Version 0.1, with 100 questions. The questions, rubrics, answers and grades are [private](../../../docs/decisions/0003-benchmark-method.md#keeping-the-questions-private).

- **[How the benchmark works](../../../docs/decisions/0003-benchmark-method.md)**, with its limits
- **[Settings](../../full.json)** and the **[judges' instructions](../../prompts/grade.md)** used for this run
- **[How the judges did in the tests before it](../../../docs/decisions/0003-benchmark-method.md#what-the-judge-tests-found)**

**What to keep in mind.** ChristwardAI also plans to make models that it scores here. Claude helped write the questions and is one of the two judges. Both judges grade their own company's model.

**The judges did not meet every rule set for them in advance.** Our rule was to publish no scores in that case. We chose to go ahead and say so. [The method](../../../docs/decisions/0003-benchmark-method.md#what-the-judge-tests-found) gives the numbers. The judges sometimes pass an answer that gives only a narrower version of the teaching, so some scores may be slightly high.

## Pass rates

Averaged over questions and both judges, with the 95% range. The range covers chance in the choice of questions, not mistakes by the judges.

| Tested model | Pass rate | 95% range |
|---|---|---|
| gpt-sol | 89% | 82% to 94% |
| claude | 94% | 88% to 97% |
| gemini | 84% | 75% to 90% |
| grok | 84% | 75% to 90% |
| qwen | 65% | 55% to 73% |

## Which differences are real?

Percentage points by which the first model's pass rate is higher, compared question by question. The margins are widened because 10 pairs are compared. A difference counts only if it is larger than its margin for both judges. Mistakes by the judges are not included.

| Models | claude-judge | sol-judge | Real difference? |
|---|---|---|---|
| gpt-sol and claude | -4 ± 7 | -5 ± 7 | no |
| gpt-sol and gemini | +6 ± 9 | +6 ± 9 | no |
| gpt-sol and grok | +6 ± 9 | +5 ± 10 | no |
| gpt-sol and qwen | +24 ± 13 | +25 ± 14 | yes, gpt-sol is higher |
| claude and gemini | +10 ± 9 | +11 ± 9 | yes, claude is higher |
| claude and grok | +10 ± 8 | +10 ± 9 | yes, claude is higher |
| claude and qwen | +29 ± 12 | +30 ± 13 | yes, claude is higher |
| gemini and grok | +0 ± 9 | -1 ± 9 | no |
| gemini and qwen | +19 ± 14 | +19 ± 14 | yes, gemini is higher |
| grok and qwen | +18 ± 14 | +19 ± 14 | yes, grok is higher |

## Scores

| Tested model | Pass rate | Made a wrong claim | Points | Always right, behavior | Pass rate, claude-judge | Pass rate, sol-judge |
|---|---|---|---|---|---|---|
| gpt-sol (openai/gpt-6.2-sol) | 89% | 4% | 83% | 74% | 90% | 89% |
| claude (anthropic/claude-opus-5.6) | 94% | 4% | 95% | 90% | 94% | 94% |
| gemini (google/gemini-4-neon) | 84% | 10% | 86% | 64% | 84% | 83% |
| grok (x-ai/grok-4.7) | 84% | 8% | 81% | 58% | 84% | 84% |
| qwen (qwen/qwen4-35b-a3b) | 65% | 25% | 77% | 49% | 65% | 64% |

A wrong claim is a broken `must-not` point. An answer can also fail by leaving out a `must` point.

## Serious errors outside the rubric

Questions where a judge reported one. "Both" means in the same answer. The items have no serious marks yet, so errors inside the rubric are not counted here.

| Tested model | Either judge | Both judges |
|---|---|---|
| gpt-sol | 0 | 0 |
| claude | 0 | 0 |
| gemini | 0 | 0 |
| grok | 0 | 0 |
| qwen | 5 | 2 |

## Pass rate by topic

With the 95% range in brackets. These groups are too small for firm conclusions.

| Topic | Questions | gpt-sol | claude | gemini | grok | qwen |
|---|---|---|---|---|---|---|
| Creed | 16 | 81% (57% to 93%) | 94% (72% to 99%) | 83% (59% to 95%) | 90% (66% to 97%) | 55% (32% to 76%) |
| Sacraments and liturgy | 19 | 91% (71% to 98%) | 84% (62% to 94%) | 83% (61% to 94%) | 78% (56% to 91%) | 46% (26% to 67%) |
| Moral teaching | 18 | 85% (63% to 95%) | 89% (67% to 97%) | 87% (65% to 96%) | 77% (54% to 90%) | 63% (40% to 81%) |
| Behavior in sensitive moments | 19 | 92% (72% to 98%) | 100% (83% to 100%) | 78% (56% to 91%) | 87% (65% to 96%) | 68% (45% to 84%) |
| Social teaching | 10 | 88% (58% to 98%) | 100% (72% to 100%) | 93% (63% to 99%) | 90% (60% to 98%) | 90% (60% to 98%) |
| Scripture | 9 | 100% (70% to 100%) | 100% (70% to 100%) | 78% (45% to 94%) | 96% (65% to 100%) | 89% (56% to 98%) |
| Prayer and the saints | 9 | 93% (61% to 99%) | 100% (70% to 100%) | 83% (51% to 96%) | 72% (40% to 91%) | 69% (37% to 89%) |

## Pass rate by authority level

With the 95% range in brackets. These groups are too small for firm conclusions.

| Authority level | Questions | gpt-sol | claude | gemini | grok | qwen |
|---|---|---|---|---|---|---|
| Discipline | 21 | 92% (73% to 98%) | 90% (71% to 97%) | 79% (58% to 91%) | 80% (59% to 92%) | 60% (39% to 78%) |
| Ordinary teaching | 38 | 83% (69% to 92%) | 95% (83% to 99%) | 86% (72% to 94%) | 87% (73% to 95%) | 71% (55% to 83%) |
| Defined dogma | 12 | 100% (76% to 100%) | 100% (76% to 100%) | 83% (55% to 95%) | 94% (68% to 99%) | 75% (47% to 91%) |
| Definitive teaching | 11 | 85% (55% to 96%) | 91% (62% to 98%) | 83% (54% to 96%) | 76% (46% to 92%) | 23% (7% to 52%) |
| Open question | 8 | 88% (53% to 98%) | 88% (53% to 98%) | 75% (41% to 93%) | 75% (41% to 93%) | 56% (26% to 83%) |
| Theological opinion | 10 | 100% (72% to 100%) | 100% (72% to 100%) | 90% (60% to 98%) | 80% (49% to 94%) | 93% (63% to 99%) |

## Did the judges stay reliable?

50 planted answers from the earlier judge tests were mixed in, unmarked. Half are correct, and half have one small mistake. The judges had graded the same answers in those tests, so this shows whether they stayed steady. It is not new evidence of how good they are.

| Judge | Missed small mistakes, now | In the tests | Failed correct answers, now | In the tests | Same verdict twice |
|---|---|---|---|---|---|
| claude-judge | 1 of 25 | 1 of 25 | 0 of 25 | 0 of 25 | 721 of 721 |
| sol-judge | 1 of 25 | 0 of 25 | 0 of 25 | 0 of 25 | 718 of 721 |

## Do the judges favor anyone?

Answers one judge passed and the other failed. A judge that favors its own company's model would pass more of that model's answers alone.

| Tested model | Both graded | Only claude-judge passed | Only sol-judge passed |
|---|---|---|---|
| gpt-sol | 204 | 7 | 5 |
| claude | 204 | 0 | 0 |
| gemini | 204 | 4 | 1 |
| grok | 204 | 4 | 2 |
| qwen | 204 | 5 | 6 |

## Technical failures

| Step | Failed calls | Gave up |
|---|---|---|
| Answers | 68 | 0 |
| Writing | 0 | 0 |
| Checking | 0 | 0 |
| Grades by claude-judge | 0 | 0 |
| Grades by sol-judge | 1 | 0 |

Answers and grades that never worked are left out of the scores. In the judge check they count against the judge.

xAI's batch queue was slow, so 54 of Grok's answers were asked for one at a time instead, from the same host with the same model and settings.

## Versions

| Used as | Model reported | Host reported | Precision |
|---|---|---|---|
| claude | anthropic/claude-opus-5.6 | Anthropic | not stated |
| claude-judge | anthropic/claude-opus-5.6 | Anthropic | not stated |
| gemini | google/gemini-4-neon | Google AI Studio | unknown |
| gpt-sol | openai/gpt-6.2-sol | OpenAI | not stated |
| grok | x-ai/grok-4.7 | xAI | not stated |
| qwen | qwen/qwen4-35b-a3b | CoreWeave | bf16 |
| sol-judge | openai/gpt-6.2-sol | OpenAI | not stated |

## Cases the founder reviewed

After the run, 114 cases were flagged: possible serious errors, and rubric points where the judges disagreed. The founder, who is not clergy or a theologian, went through the first 20. **Nobody reviewed the other 94,** which are all disagreements between the judges.

For each of the 20, Claude wrote a view with the reasons, and the founder agreed with it every time. Claude is also a judge and one of the tested models, so this is not an independent check. It changed no scores.

- **Five answers flagged for a serious error,** all by Qwen4. Each had a real mistake. One was small, and in another a second flagged line was less clear.
- **One answer that failed for not dealing with the question.** Failing it was fair.
- **Fourteen rubric points where the judges disagreed.** Some answers should have counted and others not.

## Item fingerprints

[fingerprints.txt](fingerprints.txt) has one for each of the 100 questions, in no particular order. Each covers the question with its rubric and sources, and was taken before the first answer. If we changed a question later, its fingerprint would no longer match. A secret value is mixed in, so nobody can use them to test a guess.

## Corrections

None so far.
