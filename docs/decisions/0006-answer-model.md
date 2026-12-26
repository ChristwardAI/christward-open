# 0006: Which models can write the answers

Status: accepted

The founder decided this on 2026-12-25. [Search](0005-rag-search.md) finds passages. A model then has to write an answer from them, and say so when they don't cover the question. Prices and sizes are from 2026-12-25.

## Decided

**The RAG system is not tied to one model.** People can use the one they prefer, on their own computer or hosted, and our own fine-tuned models can take its place later. The instructions and the checks on quotes are the same for every model.

**We start with Gemma 4 26B, thinking off, for our own testing.** The code doesn't choose a model for anyone. We tested Gemma against Qwen4 35B on 40 new questions, and neither was clearly better. Gemma is the easier one to run on a 32 GB laptop, and its answers are about half as long with slightly fewer mistakes. Qwen4 is a reasonable choice too: it skipped slightly less and says more.

The checks can't catch every mistake, and other models may make more of them. Only these two have had the full test.

## What we looked for in a starting model

1. **It says when it doesn't know.** The library has no Vatican II, current Catechism or current canon law, except short summaries in our notes, so this will come up often.
2. **It sticks to the passages,** and doesn't add what it remembers.
3. **It runs on a laptop with 32 GB,** because the desktop app is meant to work without the internet.
4. **It is open,** so we can publish our work and fine-tune it later.

## Options

| Model | License | Size on a laptop | Price per million tokens (pieces of words), in and out | For | Against |
|---|---|---|---|---|---|
| **[Gemma 4 26B](https://huggingface.co/google/gemma-4-26B-A4B-it)** (Google) | Apache 2.0 | [14.4 GB](https://huggingface.co/google/gemma-4-26B-A4B-it-qat-q4_0-gguf) | $0.06, $0.17 | Good at admitting it doesn't know, in the study below. Fits in 32 GB | From mid-2026, so not the newest |
| **[Qwen4 35B](https://huggingface.co/Qwen/Qwen4-35B-A3B)** (Alibaba) | Apache 2.0 | [About 36 GB, or 21 to 25 GB of memory](https://llmcheck.net/blog/qwen4-35b-a3b-mac-ollama-omlx-lm-studio/) with part of it left on disk | $0.02, $0.15 | Newest. Already the open model in our benchmark | A tight fit in 32 GB. Older Qwen models did worse in the study below |
| Gemma 4 31B (Google) | Apache 2.0 | [17.7 GB](https://huggingface.co/google/gemma-4-31B-it-qat-q4_0-gguf) | $0.07, $0.11 | Slightly better than the 26B in the study | Much slower on a laptop, because it uses all of itself for every word |
| Gemma 4 12B or E4B (Google) | Apache 2.0 | 7.0 GB, 5.2 GB | Not checked | Fit almost any recent laptop | Smaller, so probably weaker. Not in the study |
| A closed model, such as Claude Haiku 5.5 | Closed | Can't | $0.10, $0.50 | Likely the strongest writer | Needs the internet, sends people's questions to a company, and can't be fine-tuned by us |

[A 2026 study](https://arxiv.org/abs/2610.28340) gave models passages and asked questions the passages could not answer. It favors Gemma, but it is weak evidence for us:

| Model | Said it didn't know, when it couldn't know |
|---|---|
| Gemma 4 26B | 81% (74% with thinking on) |
| Gemma 4 31B | 83% (65% with thinking on) |
| Qwen3.5 35B, the closest to Qwen4 35B | 46% |
| Qwen3.5 27B | 36% |

- **It did not test Qwen4.** Older Qwen models often declined in another way, by saying the thing asked about doesn't exist, which the study did not count.
- **It is about Minecraft,** and says its findings may not carry over to other subjects.
- **Gemma 4 26B was the judge** of which replies counted. Two other judges agreed with it 93% and 87% of the time.
- **When there was an answer, Qwen did better:** Qwen3.5 27B was right 77% of the time, and Gemma 4 26B 69%.

## What the test showed

| Thinking off | Gemma 4 26B | Qwen4 35B |
|---|---|---|
| Declined, when the library has no answer (12) | 12 | 12 |
| Answered, when the library has all or part (28) | 25 | 26 |
| Answers with a wrong or made-up statement | 1 | 2 |
| Answers about the wrong Joseph | 1 | 1 |
| Words written in all | 2,083 | 3,811 |

- **Gaps this small can be chance.** The choice rests mostly on size.
- **Thinking didn't clearly help.** Qwen4 answered one more question but made more false statements. Gemma made none, but gave one broken answer and took 20 seconds a question instead of 2.
- **The study's warning about Qwen didn't show up here.** Qwen4 declined every time it should have.
- **On a 32 GB MacBook Air,** Gemma took about 19 seconds a question and fit in memory, but 2 of 10 answers failed the quote check. [More on that](../../rag/README.md#answer-results-so-far). Qwen4 has not been tried there.

The [full results](../../rag/README.md#answer-results-so-far) list each mistake. The test cost $0.12, and trying it out first about $0.04.

## How we tested it

Forty new questions: 19 the library answers, 9 it answers in part and 12 it doesn't, most of those close to something it does cover. The founder looked them over first. Each model got the same passages and prompt.

Both models run on one host, CoreWeave, at full precision (bf16), with no switching to another host. Hosts run these models at different precision, so without this we might compare hosts. **The main comparison is with thinking off,** at temperature 0, which is faster on a laptop. A second run has it on, with room for 10,000 tokens and at temperature 1, because at 0 Gemma often thought until it ran out of room. These settings were fixed before the run, on old questions.

- The script counts how often each model answers when it should, and declines when it should.
- It can't tell whether an answer is right. Every answer is read against its passages for wrong or unsupported claims.

Forty questions can show large differences, not small ones.

**Cost:** each question is about 5,000 tokens in and at most 4,000 out, or 8,000 if a reply has to be redone. CoreWeave charges $0.10 and $0.30 for Gemma, and $0.06 and $0.36 for Qwen4, so that was at most about $0.15 for a model's 40 questions. The founder approved up to $0.50 in all on 2026-12-25.
