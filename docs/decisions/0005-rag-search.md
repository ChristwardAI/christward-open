# 0005: How RAG searches the library

Status: accepted

The founder chose the recommendation on 2026-12-24. The next step is the prototype and its test. RAG means finding the right passages first, then having a model answer from them. This is about the finding. Prices, versions and test results are from 2026-12-25.

## Decided

**Search by keyword and by meaning together, from one local SQLite file, with a small open model for the meaning part. No vector database.** We write only a thin layer for what is particular to these texts, such as never passing off an objection in the *Summa* as Aquinas's view.

It costs nothing to run, works offline, and can move into an app or behind an API later. Everything else calls one search function, so what is behind it can be swapped. The first step would be a small prototype that [has to prove itself](#how-we-would-test-it) against plain keyword search.

## Do we need a vector database?

A vector database stores lists of numbers that capture what a text means, and finds the closest ones fast. The speed matters with millions of passages. We have 63,790.

We timed the search on a 4-core cloud machine without a graphics card, using random numbers in place of real ones, which does not affect the speed:

| Search over all 63,790 passages | Time | Size |
|---|---|---|
| Keyword, with SQLite's built-in search | About 4 ms, 14 ms at worst | 45 MB |
| Meaning, comparing with every passage (768 numbers each) | About 2 ms | 196 MB |
| Meaning, with shorter lists (256 numbers each) | About 1 ms | 65 MB |

Comparing with every passage is also exact, while large vector databases usually take shortcuts that can miss a match. Turning the user's question into numbers takes extra time, which we have not measured. The library could grow many times over before this became slow.

## Why keyword search is not enough

We tried 18 everyday questions with keyword search alone. It did well when the question used the text's own words, and badly when it did not:

- "Why did Jesus give Peter the keys?" put Matthew 16:19, "I will give to thee the keys", in 21st place, behind verses that only repeat the names.
- "What does the Bible say about worrying?" missed Matthew 6:34 completely, because the Douay-Rheims says "Be not therefore solicitous for to morrow".

People will ask in modern English and our texts are old, so this will happen often. Search by meaning is made for this, but **we have not yet tested it on our texts**. It has its own weakness with exact names and citations, which is why we want both. In [one 2026 comparison](https://arxiv.org/abs/2604.01733) on financial documents, the right document was in the top five 64% of the time with keywords, 59% with meaning and 70% with both. A second model that re-sorted the results raised that to 82%. Our texts are very different, so those numbers only suggest what to try.

## Options

| Option | For | Against |
|---|---|---|
| Keyword search only | Simplest. No AI model needed | Misses old wording, as shown above |
| **Keyword and meaning, in a SQLite file** | Free, offline, one file to ship. SQLite runs on desktops and phones | We write and test the thin layer that joins the two |
| [LanceDB](https://github.com/lancedb/lancedb), a vector database that runs inside our program | Free, open source, and has keyword search too. Good for far larger collections | A download of about 100 MB for speed we don't need |
| A database server, such as [Qdrant](https://qdrant.tech/pricing/) | Suits a busy cloud service. Has a free tier for testing | Another service to run. When hosted, people's questions leave their device |
| Our own vector database | Full control | A lot of work on a problem others have solved |
| Let the model search repeatedly with its own keywords | [One study](https://arxiv.org/abs/2602.23368) reports over 90% of ordinary RAG's results without a vector database | Likely slower, and small local models may search poorly. Each model would find different passages, which breaks our rule that compared models get the same documents |

The last option can be added later for the apps, using the same search underneath.

SQLite add-ons for vectors exist, but [sqlite-vec](https://github.com/asg017/sqlite-vec/releases) and SQLite's own [vec1](https://sqlite.org/vec1/doc/trunk/doc/vec1.md) are both before version 1.0. We can store the numbers in an ordinary table and do without them.

## The model for the meaning part

| Candidate | Size | License |
|---|---|---|
| [EmbeddingGemma 2](https://huggingface.co/google/embeddinggemma-2) (Google) | 270M parameters for text | Apache 2.0 |
| [Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) (Alibaba) | 600M parameters | Apache 2.0 |

Both are meant to be small enough for a laptop. We would test both on our texts and keep the better one. Changing it later only means rebuilding the search file. A re-sorting model comes in only if the tests show it is needed. We also time the winner on a MacBook Air.

## What we would write ourselves

- **Objections stay labeled.** In our trial, 25 of the 90 top-five results were objections, which are views Aquinas answers. If search finds one, it also returns his answer and the reply.
- **Verses come with their neighbors,** since one verse is often too short to understand alone.
- **Notes on outdated passages always travel with them.**
- **Modern book names and Psalm numbers work,** and so do citations typed directly, such as "John 6:54".
- **Search can say it found nothing good.** The library has no Vatican II, current Catechism or current canon law. Asked "Who was Pope during World War II?", keyword search returned a passage about Leo IV, a ninth-century pope. How to detect this reliably is the least certain part of the plan.

## How we would test it

1. Write about 60 everyday questions, each with the passages that should be found. Some have no answer in the library. They are written for this test and never taken from the private benchmark.
2. The founder looks over the list, because it defines what "good" means.
3. Set aside a third of the questions, unused until the end, so we don't tune to the test.
4. Compare keyword, meaning, both, and both with re-sorting. Measure how often the right passages are in the top ten.
5. Keep the simplest version that does about as well as the best, and report the results even if they are poor.

Sixty questions can show large differences, not small ones.

## When to look again

Move to a database server or LanceDB if search becomes too slow, the library reaches around a million passages, or a cloud service needs many people searching while texts change. The passages and their ids stay the same, so only the search file would be replaced.
