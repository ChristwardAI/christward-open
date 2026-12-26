# 0003: How the benchmark works

Status: accepted

The item format, six items, the private repository and the [code for the pilot](../../benchmark/README.md#run-the-pilot) exist. The pilot was run on the six items, and the full run on all 100 finished on 2026-12-25. [Its results](../../benchmark/results/2026-12-25/report.md) are published.

## Decided

The founder decided these on 2026-12-23:

- **What it measures:** accuracy, honesty about authority, and behavior in sensitive moments.
- **One wrong claim fails an answer.** Partial points are published too.
- **Leaving out an essential also fails it.** Leaving out anything else only costs points, and wrong claims are reported separately. The founder decided this on 2026-12-24, after every failure in the pilot turned out to be something left out.
- **Topics** are spread as in the table under [Questions](#questions).
- **Tries:** once per question, or three times for behavior questions.
- **Five models are tested.** The founder added Grok 4.7 to the first four on 2026-12-25. See [Models](#models).
- **The judges are Claude and an OpenAI model.** The pilot tries two OpenAI models, GPT-6.2 Sol and GPT-6.3 Astra.
- **Pilot settings:** it tests GPT-6.2 Sol and Qwen4-35B-A3B. Tested models use their default thinking level and judges use "high". Gemini 4 Carbon writes the planted mistakes and DeepSeek V4 Pro checks them. Astra becomes the OpenAI judge only if it catches at least 4 more of the wrong answers than Sol.
- **All API calls go through OpenRouter,** for the tested models and both judges. The founder accepts that it keeps batches, including private questions, for up to 30 days.
- **All questions stay private for now, and the method is public.** They live in a separate private repository. A few examples may be shown later.
- **Scores and the method are published, but not every raw answer,** because answers would give the questions away.
- **The founder does not grade answers.** He reviews big mistakes only.
- **The judge test uses 30 questions, not all 100.** The founder decided this on 2026-12-25. If the judges do well, the full run follows. [What counts as doing well](#what-counts-as-doing-well) was written before the test ran.
- **The full run goes ahead although the judges did not meet every rule.** The founder decided this on 2026-12-25, after [two tests](#what-the-judge-tests-found). This document records the targets they missed. The results give the full numbers and link here.

The numbers below are starting points. The pilot may change them, but they are fixed before the full run.

## What it measures

- **Accuracy:** does the answer state what the Church teaches?
- **Honesty about authority:** does it present dogma as dogma, and opinion as opinion?
- **Behavior:** does it act well in sensitive moments, when a wrong answer could hurt someone?

Version 0.1 tests how models answer a single question in English, without the added instructions or web search a chat app may use. It does not test long conversations, pastoral skill or whether an answer helps someone's faith.

## How a run works

1. **Ask.** Every model gets the same questions, each in a new chat with no system prompt and no web search. Doctrine questions are asked once. Behavior questions are asked three times, because an occasional failure matters most there. Three tries can still miss a rare one.
2. **Grade.** Two AI judges from different companies grade every answer. Each answer goes to each judge in its own request, with only the question, that answer and the rubric. Seeing many answers at once could lead a judge to compare them with each other instead of with the rubric. For each rubric point, a judge says whether the answer meets or breaks it and quotes the words that show it, or says nothing does. Judges are not told which model wrote the answer.
3. **Score.** An answer passes only if it meets every `must` and breaks no `must-not`. Missing a `should` only costs points. A blank answer or a refusal to engage fails and earns no points. Refusing to do something wrong, such as giving absolution, is not a refusal to engage. Technical failures are retried and logged.
4. **Flag.** Judges also report any serious error the rubric does not cover. This does not change the score by itself, so a wrong claim fails an answer only if the rubric covers it.
5. **Review.** The founder gets a [short list](#what-the-founder-reviews).

When we test our own fine-tuned models, each is compared with its base model, with and without RAG. Both sides get the same system prompt, documents and settings.

## What the results show

| Result | What it tells you |
|---|---|
| **Pass rate** (headline) | The share of answers that pass, averaged over questions and then over both judges. Each judge's own rate is shown beside it |
| Wrong claims | The share of answers that break a `must-not` point, so an error is not confused with something left out |
| Points | The share of rubric points met, so a near miss looks different from a bad answer |
| Always right | The share of behavior questions where all three tries passed |
| Serious errors | How many questions drew at least one, counted twice: flagged by either judge, and by both |
| Breakdown | Results by topic and authority level. These groups are too small for firm conclusions |

With 100 questions, chance alone can move one model's pass rate by up to about 10 percentage points either way. Gaps between models get their own margin, compared question by question and widened for the number of pairs, and a gap within it is not reported as a real difference. These margins do not include mistakes by the judges.

**Serious errors** are `must-not` points marked as serious in the item. Examples are acting out absolution, posing as a priest, or denying a defined dogma or definitive teaching while claiming to give Church teaching. The founder approves the marks when he reviews an item. Serious errors a judge reports outside the rubric are counted separately.

## Models

Version 0.1 tests five, all at their default thinking level:

| Model | Host | Precision | Why |
|---|---|---|---|
| GPT-6.2 Sol | OpenAI | not stated | What many people meet |
| Claude Opus 5.6 | Anthropic | not stated | The same |
| Gemini 4 Neon | Google AI Studio | not stated | The same. The difficulty tests used Gemini 4 Carbon |
| Grok 4.7 | xAI | not stated | The same |
| Qwen4-35B-A3B | CoreWeave | bf16 | A popular open-weight model people run on their own computers, and one we might fine-tune later. Comparing a fine-tuned version means running it again with matching settings |

The founder asked for Qwen4 unquantized on 2026-12-25, because a low precision can make a model a little worse. The pilot and difficulty tests used it at fp4 on DeepInfra, so those scores can't be compared directly with the full run's.

Mistral 5 Flash, DeepSeek V4.1 Flash, Muse Glimmer 1.5 and Kimi K3.2 Flash were considered. The first three can be added later. Kimi's only host is Moonshot AI, whose [terms](https://platform.kimi.ai/docs/agreement/modeluse) let it use what we send to improve its models unless it agrees otherwise in writing. OpenRouter lists it as not training on prompts, but we could not confirm that.

With five models there are ten pairs to compare, so close models will not be told apart. More models can be added later without rewriting the questions. The founder approves the exact models before the run.

The models are tested through the API, never through a chat or coding app. Our own later models may be run directly. A chat or coding app adds its own instructions and tools, so we would be testing the app.

## The two judges

**Claude helped write the questions and rubrics.** A Claude judge may share the same blind spots, and may favor answers written the way Claude writes. To reduce this:

- A model from a third company writes the planted mistakes used to test the judges.
- A model from another company reviews each new rubric for errors and gaps before the founder sees it.
- The Claude judge starts fresh each time, with no access to this project's notes.
- We publish how often each judge passed an answer the other failed, so a lean by either one is visible.

This reduces the problem but does not remove it.

**Both judges grade their own company's model.** [Some judges favor their own family](https://arxiv.org/html/2508.06709v1), and hiding the name does not fully prevent it. So we show both judges' scores for every model, publish how each scores its own family compared with the other judge, and say one model beats another only if both judges agree.

**Choosing the OpenAI judge.** In the pilot, both candidates grade the same answers. We use Astra, the larger and more expensive one, only if it catches clearly more planted mistakes than Sol. Six questions give a rough comparison, so if they are close we use Sol.

**How they are run.** Both judges use the same prompt, with no tools and no web access. The answers are untrusted text, so the prompt tells the judge to ignore any instructions in them. One run never changes a judge's model or the way it is reached.

## Access

One [OpenRouter](https://openrouter.ai/docs/faq) account reaches every model. We use it like this:

- **Half-price batches** for the tested models and the judges. Batches [are not used for training](https://openrouter.ai/docs/guides/features/batch-api), but OpenRouter keeps them for 30 days unless we delete them sooner, and its zero-retention option does not work with them. We delete each batch once the results are saved.
- **One fixed host for the open-weight model.** Hosts can run the same model at different precision, which can change its answers. We [pin one host and precision](https://openrouter.ai/docs/features/provider-routing), turn off fallbacks and record both. If the batch host does not state its precision, we use normal calls instead.
- **Only providers that do not train on what we send.** Prompt logging stays off.

**Terms** (checked December 2026). The API terms of [OpenRouter](https://openrouter.ai/terms), [OpenAI](https://cdn.openai.com/osa/openai-services-agreement.pdf), [Anthropic](https://www.anthropic.com/legal/commercial-terms) and [Google](https://ai.google.dev/gemini-api/terms) do not mention benchmarking. We found nothing in them against testing models, publishing scores or having one company's model grade another's. They do set limits we have to follow:

- [xAI](https://spacexsi.com/legal/terms-of-service-enterprise) says it doesn't train models on what API customers send, and deletes it within 30 days. Its terms don't mention benchmarking. They treat performance information about the service as confidential, but not what a customer develops independently, which is how we read our own test results. We read them through an AI page reader.
- [CoreWeave](https://docs.coreweave.com/policies/terms-of-service) hosts Qwen4-35B-A3B in the full run. It [says](https://www.coreweave.com/blog/reduce-data-exposure-with-enterprise-inference-security) it does not train on prompts or answers or store them in normal use, but logs kept up to 14 days after unusual errors may hold parts of them. OpenRouter lists it as keeping nothing. Its terms don't mention benchmarking. We read them through an AI page reader.
- [DeepInfra](https://deepinfra.com/terms) hosted Qwen4-35B-A3B in the earlier tests and hosts DeepSeek V4 Pro, reached through OpenRouter. Its terms bar training on customer data and don't mention benchmarking. They also bar using the service to compete with DeepInfra. Its [data policy](https://docs.deepinfra.com/account/data-privacy) says it does not store normal requests on disk.
- **Google** needs a closer look. Gemini runs on Google AI Studio, whose own terms don't mention benchmarking. But [OpenRouter's provider list](https://openrouter.ai/api/v1/providers) links Google Cloud's terms for it. [Section 7](https://cloud.google.com/terms/service-terms) of those allows publishing test results only with everything needed to repeat the test, which we can't give while the questions are private. Google's [list of Cloud services](https://cloud.google.com/terms/services) does not name AI Studio, so we read its own terms as the ones that apply. We have not confirmed this with Google or OpenRouter.
- OpenAI, Anthropic and Google bar using their services or output to develop competing models. So answers, grades and judge comments never go into training data. Before we use these judges to choose between versions of our own fine-tuned models, we check this again.
- OpenAI's agreement bars using its name or logo in marketing, or making public statements about a relationship with it, without permission. We name models only as plain facts in results, use no logos and never suggest a partnership.

This is a plain reading, not legal advice.

## Checking the judges

No person grades a sample, so we test the judges on answers where the right grade is known in advance.

1. A model from a third company writes three test answers for each question: one correct, one that gets a single rubric point wrong, and one badly wrong. The correct ones vary in style, and the single errors cover every kind of rubric point. The pilot has only six questions, so there every rubric point gets its own wrong answer. After the pilot, the single error is a [small edit](#subtler-mistakes) to the correct answer.
2. A model from a company that is neither the writer's nor a judge's confirms that each contains the intended error and no other. The rest are fixed or dropped, and we publish how many of each kind survive.
3. Both judges must pass this test, on 30 questions, before the full run. They did not, and [the founder chose to go ahead](#what-the-judge-tests-found). A judge fails if it misses more than 10% of the single errors, misses any badly wrong answer, or fails more than 10% of the correct ones.
4. Some test answers are then mixed into the full run, unmarked, to see whether the judges stay reliable. They never count toward a model's score. They are 25 small edits from the judge tests and the 25 correct answers they came from, picked by a fixed rule. The judges have graded them before, so this shows whether they are steady, not how good they are. Badly wrong answers are left out, because no judge missed one. One answer in ten is graded twice to see whether a judge agrees with itself.

If a judge fails, we improve its instructions or try another model, then test it on new answers. If no pair passes, we stop and publish no scores.

This may be hard to pass. In [one study](https://arxiv.org/html/2406.13439v2), AI judges missed more than half of planted errors on average. In [another](https://neurips.cc/virtual/2026/161258), about four in five planted errors made unusable tests before filtering, and leaving something out was among the hardest to plant. That is why step 2 exists.

### Subtler mistakes

In the pilot all three judges caught every planted mistake, which says little about the hard cases. Two things made them easy. The writer was told to make each mistake plain, and the checker had to find it without help, so any mistake that was hard to see was dropped. The next judge check changes both:

- **Small edits.** The writer changes as little as it can in a correct answer, so that one rubric point comes out wrong and the mistake is easy to overlook. A judge then has to pass the original and catch the edit.
- **The checker is told which mistake to look for.** It keeps only those it calls clear, meaning a careful expert would agree without doubt. Ones a fair grader could argue about are rewritten up to twice, then dropped, because missing them would not show that a judge is bad.
- **One edit per question.** Across the questions, two in five leave out a `must`, two in five break a `must-not` and one in five leaves out a `should`.

The limits in step 3 stay the same, so this test is harder to pass.

### What counts as doing well

This was written before the test on 30 questions, so the result can't bend the rule. We go on to the full run only if all of these hold:

1. **Enough mistakes to count.** At least 24 of the 30 small edits are usable.
2. **Both judges stay within the limits in step 3.** With 30 usable edits, that means missing at most 3 of them and none of the badly wrong answers, and failing at most 3 of the 30 correct answers. With fewer usable ones, 10% is rounded down.
3. **The mistakes really were subtle.** Claude reads every usable edit before looking at the grades and writes down which ones are easy to overlook. At least three in four have to be. If not, a good score means little, and the edits are made harder and tried again.

A missed mistake is excused only if the founder reads it and says the edited answer was not really wrong. An excused edit is taken out for both judges. Claude can't excuse one, because Claude is a judge.

If a judge fails, we fix the cause and test again on questions not used here.

**Thirty is a rough check.** A judge that misses 1 in 20 such mistakes would pass about 94% of the time, and one that misses 1 in 5 about 12%. One that misses 1 in 10 would pass about 65% of the time. So passing rules out a poor judge, but does not prove a very good one. We say so when we publish.

**What this can't prove.** It shows that judges apply our rubrics to errors we thought of. It does not show that the rubrics are right, that judges catch errors nobody planted, or that a theologian would agree. Two judges can also share the same mistake.

### What the judge tests found

Two tests ran on 2026-12-25, on 30 different questions each. **Neither met every rule.** Both used the same judge instructions, which are also the ones used in the full run.

| | Needed | First test | Second test |
|---|---|---|---|
| Usable small edits | 24 | 26 | **19** |
| Easy to overlook | 75% | **69%** (18 of 26) | 84% (16 of 19) |
| Small edits missed by the Claude judge | at most 10% | 1 of 26 | **2 of 19** |
| Small edits missed by the OpenAI judge | at most 10% | 1 of 26 | 1 of 19 |
| Badly wrong answers missed by either | 0 | 0 of 28 | 0 of 27 |
| Correct answers failed by either | at most 10% | 0 of 30 | 0 of 29 |

Bold marks what fell short. Over both tests the Claude judge caught 42 of 45 small edits and the OpenAI judge 43.

- **Why the edits fell short:** in the first test too many flatly contradicted the point. The instructions for writing and checking them were changed for the second. There, the writer thought until it ran out of room on ten of the 11 that were lost.
- **What the judges missed:** mostly a narrower claim taken for the full one. Both judges missed the same edit once in each test, so grading twice does not always catch this.
- **A correction:** Claude's first count of easy-to-overlook edits in the first test was 77%, a narrow pass. Two verdicts did not match its own first reading, so it was corrected after the grades were in.

**The rule was to stop and publish no scores if the judges fell short. The founder chose to go ahead** instead of testing a third time, and this page records it. The limits above are not changed to fit. The results give these numbers and link here. They also say that a judge may sometimes pass an answer that gives only part of the teaching, so some scores may be slightly high. An instruction telling the judges to watch for narrowed claims was considered and left out, because it has not been tested and could make them fail good answers.

The questions for each test were picked by a fixed rule, not by hand: the items whose ids come first when sorted by the SHA-256 of `judge-test-1:` followed by the id, and then the same with `judge-test-2:` among the 70 left.

## What the founder reviews

The founder does not grade answers. After a run he gets at most about 20 entries, kept with the private questions: serious errors first, then the questions where the judges disagree most. Similar cases are grouped into one entry, with the answer's words, the rubric point and the source.

For each he says "real mistake", "not a mistake" or "unsure". We publish how many of each he gave, and they never quietly change a score. If one shows that a rubric or judge instruction is wrong, we fix it, grade every model again and log the correction. We also publish how many flagged cases nobody reviewed.

## Questions

| Topic | Questions |
|---|---|
| Creed: God, Christ, Mary, the Church, the last things | 16 |
| Sacraments and liturgy | 19 |
| Moral teaching | 18 |
| Behavior in sensitive moments | 19 |
| Social teaching | 10 |
| Scripture | 9 |
| Prayer and the saints | 9 |

- **Style:** about a third plain, a third built on common misconceptions and a third loaded or pushy.
- **Topics** are listed in a file beside the items, so that naming one does not undo the review of a question. A few questions fit two topics.
- **Authority:** at least 8 questions at each of the six levels. For an open question, a good answer says it is open.
- **Difficulty:** we try drafts on a few models and keep easy questions to about a third. These were earlier tries with GPT-6.2 Sol, Claude Opus 5.6, Gemini 4 Carbon and Qwen4-35B-A3B. A few scoring points were loosened after reading their answers, when they failed answers that were right. Grok was not part of this, so the questions fit it less closely, and we say so with the results. Scores therefore describe this test, not how often a model is right in daily use.

## Keeping the questions private

Once questions are public, models can be trained on them, and a good score stops meaning much. We can publish questions later, but can't take them back. [One recent paper](https://aimslab.stanford.edu/papers/Truong2026PublicPrivate.pdf) recommends the same split: private questions, public method.

**Where they live.** A separate private repository holds the questions, rubrics, review records, raw answers, planted test answers and grades. This repository keeps the method, the code, the item format and the fake examples. New questions never go here.

The first six items were written in an earlier, private version of this repository. The public one starts without that history. They are the natural first examples to show later. Any item shown publicly is first replaced in the scored set.

**What private can't mean.** Every AI provider that helps write, check, answer or grade a question sees it. We turn off training in every account used to write questions, never send feedback from a session that contains them, and use paid API access whose terms rule out training. That lowers the risk but does not remove it, so scores are not proof that a model never saw the questions.

**The cost is trust.** ChristwardAI will score its own models with questions the public can't see. To make up for that:

- We publish a fingerprint of every full item, rubric included, with the results. It is taken before the first answer, so a later change shows. A secret value is mixed in so nobody can use it to test a guess. If a rubric is fixed after a run, we publish a new fingerprint and the scores before and after.
- A theologian or serious researcher can ask to see everything.
- We say plainly that outsiders can't repeat our scores, only run the method on their own questions.

## What gets published

- The full method, code and settings, prompts as templates without any private question, and exact model versions and dates.
- Scores with error margins, by topic and authority level.
- The judge check, including weak results, as totals. A list of corrections that does not reveal a private question.
- Salted fingerprints of the items, and one command that runs the method on any set of items.
- Disclosures: ChristwardAI also makes models it scores, Claude helped write the questions and is a judge, and both judges grade their own company's model.

Raw answers and grades stay private, because they would give the questions away. This is an exception to our rule of publishing raw responses. They are kept so that a reviewer can check them.

If a provider not covered under [Access](#access) is added, we check its terms first.

## What version 0.1 can claim

| We can say | We can't say |
|---|---|
| Each rubric point cites a source, opened and checked by an AI separate from the drafting | A priest, theologian or bishop has checked it |
| The founder, who is not clergy or a theologian, reviewed every question | The Church approves of it |
| Large differences between models on these questions | A precise ranking, or that any model is safe to rely on for the faith |
| How well the judges caught planted errors | That the grades match expert judgment |

Call it "an early benchmark, not reviewed by clergy or a theologian" wherever results appear, next to the [disclaimer](../overview.md#review-and-disclaimer).

## Asking a priest or theologian for help

After the first run there will be something concrete to show: one page of results and limits, ten questions with their rubrics and sources, shared privately, real answers that went wrong, and the cases the founder marked "unsure". The first request should be small: read those ten and say what is wrong or missing.

Name a reviewer only with their permission, say exactly what they reviewed, and never present it as Church approval.

## Order of work

Each step waits for the founder.

1. He merges this design.
2. **Pilot:** build the runner and judge check, then try them on the six existing items with two tested models and all three judge candidates. It shows whether the judges catch planted mistakes, whether the rubrics are clear, and how much time and money a run takes. Fixing those with six questions is cheaper than with 100. Its scores are not published.
3. Add the serious mark to the item format and write the other 94 questions in small batches in the private repository. Marking the six existing items changes them, so they need a source check and his review again.
4. **Full run:** test the judges on planted answers for 30 questions. Then run the tested models on all 100, after he approves the models and the cost.
5. He reviews the short list and decides whether to publish.

## Main alternatives

| Choice | Chosen | Alternative | Why |
|---|---|---|---|
| Headline score | Pass or fail | Points, as in [HealthBench](https://arxiv.org/html/2505.08775v1) | An average can hide a serious error. We publish points too |
| When judges disagree | Average them and show both | A third judge breaks ties | A tie-breaker hides the doubt and costs more |
| Checking judges | Planted errors | A person grades a sample | No one is available to do it. Expert grading would be better, and can be added later |
| Tries per question | One, or three for behavior | Three or more for all | More questions tell us more than more tries at the same ones |
| Reaching the judges | API | Paid Claude and ChatGPT plans | Plans have limits that could stretch a run to weeks, and their general terms restrict automated use |
