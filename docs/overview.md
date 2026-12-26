# ChristwardAI overview

What ChristwardAI is, what it plans to make, and what has been decided. Items marked **Proposed** still need the founder's decision.

## Purpose

ChristwardAI is an independent lab building AI for Catholics. It exists so that AI represents Catholic teaching truthfully, and so that Catholics have responsible ways to use this technology.

Its AI should bring people closer to God. It should never take the place of God, the sacraments, a parish or a priest.

## Principles

1. **Truth first.** Doctrinal claims cite sources that can be checked. Uncertainty is stated.
2. **No religious authority.** The AI makes mistakes. Its answers are not official catechesis, and it never poses as a priest or saint.
3. **Honest about what it is.** Name the base models, the training data sources and the use of AI in making them.
4. **AI does the work and a person signs off.** The founder sets direction and approves what ships.
5. **Secure by default**, with extra care for what people share about their spiritual lives.

## What ChristwardAI plans to make

| Area                  | What it is                                                                   | Access                   |
| --------------------- | ---------------------------------------------------------------------------- | ------------------------ |
| Benchmark             | Tests how faithfully models represent Church teaching                        | Method open, questions private for now |
| Document library      | Searchable public collection of Catholic texts with clear sources and rights | Public                   |
| Training dataset      | Examples for fine-tuning, potentially synthetic                              | Open, where rights allow |
| Data pipeline         | Collects, cleans, generates and validates data                               | Open                     |
| Fine-tuning pipeline  | Trains and evaluates models                                                  | Open                     |
| Fine-tuned models     | Open-weight models tuned for Catholic use                                    | Open                     |
| Desktop app           | Local models with RAG and features that help people live the faith           | Closed                   |
| Mobile app            | Uses the cloud service                                                       | Closed                   |
| Cloud service and API | For people and developers without the hardware                               | Closed, possibly paid    |
| Research              | Theological and AI research, published openly                                | Open                     |
| Public presence       | Website, GitHub, Hugging Face, X                                             | Public                   |

A RAG system will answer questions from the library, with citations.

## Build order (Proposed)

1. Benchmark, with the public-domain document library alongside it
2. A document library
3. RAG system
4. Training data, fine-tuning pipeline and first model
5. Desktop app
6. Cloud service, API and mobile app

Research, testing and a light public presence run alongside.

## How each part should work

### Benchmark
- Each item has a question, a grading rubric, primary sources, an authority level and a review status.
- Authority levels: defined dogma, definitive teaching, ordinary teaching, discipline, theological opinion, open question.
- v0.1 has about 100 items and tests five models. See [how it works](decisions/0003-benchmark-method.md) and [the first results](../benchmark/results/2026-12-25/report.md).
- Publish the grading method, judge models and prompt templates. Questions, rubrics, raw responses and grades stay private for now.
- Disclose that ChristwardAI also makes models scored on it.

### Document library
- Start with public-domain works, such as the Douay-Rheims Bible, the older English *Summa Theologiae* and the Baltimore Catechism. Confirm the rights for each edition.
- Many important modern texts, including the Catechism and papal documents, are copyrighted. Cite them by title, date and paragraph, without linking to the Vatican website, until permission is granted.
- Getting the library working comes first. Permission requests follow.

### Training data
- Generate with an openly licensed model. Current candidate: DeepSeek V4.1 Flash 1214 (MIT license), used through an API.
- A stronger model double-checks the output. First confirm that its provider's terms allow this use.
- Benchmark items never enter the training data.
- The founder spot-checks samples from every batch.

### Fine-tuned models
- The main comparison is against the base model:

| Setup | Base model | Fine-tuned model |
|---|---|---|
| Model + system prompt | Yes | Yes |
| Model + system prompt + RAG | Yes | Yes |

- Use the same system prompt, documents and settings on both sides, and publish the prompt. Otherwise the results can't show whether tuning caused the gain.
- **Release bar:** the fine-tuned model beats its base model in the same setup.

### Apps
- Say clearly that the user is talking to AI.
- Point people to a priest for confession, spiritual direction and serious personal matters.
- Keep local conversations on the device by default (**Proposed**).

## Review and disclaimer

The founder reviews the early versions against the Catechism and Scripture. Clergy or a theologian can join once there is something concrete to show. Until then:

- Label releases v0.x and never describe them as Church-approved or theologian-reviewed.
- Leave disputed or unclear questions out of scoring, or label them as open.
- Give people an easy way to report errors, and keep a public list of corrections.

**Draft disclaimer:**

> ChristwardAI is an independent project. It is not affiliated with or approved by the Catholic Church. This version was made with AI assistance and reviewed by its creator, not by clergy or a theologian. It may contain errors and has no religious authority. For guidance, consult Church documents or speak with a priest.

## Decisions

| Date | Decision |
|---|---|
| 2026-12-22 | Name: Christward |
| 2026-12-22 | Benchmark, models and pipelines open; apps closed |
| 2026-12-22 | No clergy review needed for early versions; use a disclaimer |
| 2026-12-22 | Compare fine-tuned models with their base model |
| 2026-12-22 | No fixed schedule; work happens when the founder has time |
| 2026-12-23 | Public name: ChristwardAI |
| 2026-12-23 | Website on GitHub Pages for now, with no custom domain |
| 2026-12-23 | `founder-reviewed` is set after the founder says he has reviewed an item, along with a record of its fingerprint. This can be done in the pull request that adds the item. The founder's merge is the sign-off, and later edits to a reviewed item fail the tests |
| 2026-12-23 | Public files cite Vatican texts by title, date and paragraph, with no links, until the Vatican gives written permission |
| 2026-12-23 | All benchmark questions stay private for now, and the method is public. A few examples may be shown later. This changes the 2026-12-22 decision that the benchmark is open |
| 2026-12-23 | [How the benchmark works](decisions/0003-benchmark-method.md): one wrong claim fails an answer, four models are tested, and Claude and an OpenAI model are the judges. Scores are published, but not every raw answer |
| 2026-12-23 | The pilot tests GPT-6.2 Sol and Qwen4-35B-A3B. Gemini 4 Carbon writes the planted mistakes, and DeepSeek V4 Pro, hosted by DeepInfra, checks them. The larger OpenAI judge is used only if it catches at least 4 more |
| 2026-12-24 | Leaving out an essential point fails a benchmark answer. Leaving out anything else only lowers its points, and wrong claims are reported separately |
| 2026-12-24 | [How the document library works](decisions/0004-document-library.md): it serves our RAG system and developers first, and a public reading site comes later. The Baltimore Catechism No. 2 goes in first, then the Douay-Rheims Bible, then the *Summa Theologiae*. Every text is checked against a printing from 1930 or earlier, and out-of-date passages get a note |
| 2026-12-24 | [How RAG searches the library](decisions/0005-rag-search.md): by keyword and by meaning together, from one local SQLite file, with a small open model and no vector database. A prototype has to beat plain keyword search first |
| 2026-12-25 | The judges are tested on subtler planted mistakes, on [30 questions rather than all 100](decisions/0003-benchmark-method.md#what-counts-as-doing-well). If they do well, the full run follows |
| 2026-12-25 | The full benchmark run goes ahead although [neither judge test met every rule](decisions/0003-benchmark-method.md#what-the-judge-tests-found). The results say so and give the numbers. It uses the judge instructions that were tested |
| 2026-12-25 | The full run tests [five models](decisions/0003-benchmark-method.md#models): the first four and Grok 4.7, with Gemini 4 Neon in place of Gemini 4 Carbon. Carbon stays the writer of planted mistakes |
| 2026-12-25 | [The RAG system works with the model people prefer](decisions/0006-answer-model.md), and our own models can be used in it later. Gemma 4 26B is only what we test with to start |
| 2026-12-25 | [Licenses](decisions/0001-licenses.md): Apache-2.0 for code and CC BY 4.0 for our writing. Library texts keep their own rights. Datasets and model weights are decided later |
| 2026-12-25 | [All work moves to one public repository](decisions/0009-work-in-public.md). The benchmark questions stay in their own private one |
| 2026-12-25 | The library includes [our own transcription](../library/roman-catechism/README.md) of the Catechism of the Council of Trent (1923), made from the Internet Archive's scan. The Archive offers its scans for scholarship and research, so some doubt remains |
