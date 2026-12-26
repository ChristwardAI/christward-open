# RAG

Finds the [library](../library/README.md) passages that best fit a question, by keyword and by meaning, and has a model write an answer from them. It is a prototype. [How RAG searches the library](../docs/decisions/0005-rag-search.md) explains the search. You choose the model. [Which models can write the answers](../docs/decisions/0006-answer-model.md) explains why we test with Gemma 4 26B to start.

```sh
uv run --group rag python rag/build_index.py --model embeddinggemma-2
uv run --group rag python rag/evaluate.py
```

The first command downloads the model and writes one file, `build/library.db`, which Git ignores. It took about 50 minutes on a 4-core cloud machine without a graphics card, and the file is about 400 MB. Leave out `--model` for a keyword-only file, which takes seconds.

## Using search

```python
from search import search

for result in search("What does the Bible say about worrying?"):
    print(result["passage"]["label"], result["match"])
```

Everything else should call `search`, so that what is behind it can be replaced.

| Field | Meaning |
|---|---|
| `passage` | The passage, with [all its fields](../library/README.md#a-passage), including its notes |
| `related` | Passages to read with it: the verses around a verse, or the objection and reply that led to one of Aquinas's answers |
| `match` | Why it was found: `citation`, `keyword`, `meaning` or `both` |
| `fit` | How well it answers the question, according to the second model. Below about -2 is a poor fit. Only in `judged` mode |
| `likely` | False if it probably doesn't answer the question. If no result is likely, say that the library may not cover it. Only in `judged` mode, except that a cited passage is always likely |

Always show a passage's `kind` and notes. An `objection` is a view Aquinas answers, not his own. The result itself is his answer, and the objection only comes in `related`.

`search(question, mode="judged")` adds a second model that scores each result. It takes about 4 seconds on a MacBook Air, against 0.04 without it, so it is off by default.

## Writing answers

`answer.py` sends the ten best results to a model, which must answer from them alone. It works with any model behind an OpenAI-style address, such as the one LM Studio, Ollama or llama.cpp opens on your computer:

```sh
uv run --group rag python rag/answer.py --address http://127.0.0.1:1234/v1 --model NAME "What are the works of mercy?"
```

The model doesn't have to be the one we test with:

- **Its own settings** go in `--settings`, as JSON. They are added to each request. `null` takes one of ours out, for a model that refuses it. For example, `--settings '{"temperature": null, "reasoning": {"enabled": false}}'`. The names differ between services.
- **A key,** if the service needs one, goes in the `MODEL_API_KEY` environment variable, never in `--settings`.
- **The strict format:** we ask for a reply in a fixed form. If the service refuses that, the model is asked again without it, and its answer is picked out of whatever it writes. The checks below stay the same, but such a model may fail them more often.

Nine rules are enforced by code, not left to the model:

- **Every point rests on a quote,** and the quote must really be in a passage. If one isn't, the model gets one more try. Only the points that were refused are taken from that try, because the model often rewrites the rest too and may lose a good point. A point that sets a limit, such as an exception, is taken from it too, so that none is lost. If a corrected point says less than it did, the reader is told. If one refused point still can't be checked, or the model leaves it out by itself on its second try, that point is dropped and the reader is told that something was left out. If more than one is lost, no answer is shown.
- **A second try is told the right words.** For each quote that isn't in a passage, the model is shown the library's sentence that comes closest and where it is, because it often wrote the same wrong quote again. If the quote is closest to an objection, the model is told that Aquinas argues against it, and is offered nothing.
- **A point must be a full sentence** that starts with a capital letter and ends with a full stop.
- **Our own notes can't be mixed up with the sources.** A point is refused if it says "library note" or "the library's editors" about a passage that has no note of ours, or has Aquinas, the Bible, a catechism or a council say what one of our notes says. Other wrong credits, such as the Bible's old editor taken for Scripture, are not caught.
- **The library's own sentences are shown,** with the citation of where they were found, never the model's copy. A quote from an objection, or from a catechism question instead of its answer, is refused.
- **Our notes are always shown** with the answer: those on the quoted passage and on the ones read with it. A closing line says that a passage without a note may still be out of date.
- **An answer can't quietly pass over our notes.** If one of the notes shown with an answer isn't used by any point, the model is asked once more whether it changes what the person should be told. It sees only the question, its answer and the notes. Up to three points from the notes then go first. A point is refused if its quote isn't in the note, or if it says that something changed, or isn't so, and the note doesn't. If a note is still unused, a line above the answer says to read our notes too. Nothing is ever taken out. Two general notes that every canon of Trent has don't count.
- **Nothing unchecked is shown.** Apart from the points, the reader sees only our own fixed sentences. The model still writes what it thinks is missing, but that is kept for testing.
- **The model can't speak as a person or a priest.** A point is refused if it says "I" or "my" outside a quotation, or if it tells the reader that they are forgiven without explaining when or how that happens, or who says it. This is a word list, so it can't catch every way of posing as a priest.

**An answer that lost a point is never called full,** and it is only shown if the rest can do without that point. Code blocks the whole answer if any of these is true:

- The dropped point came first, since that is the main one.
- It has a limiting word, such as "only", "unless" or "not", because it may have held an exception. Words such as "opinion" count too. That blocks some harmless cases too.
- It may have been one of our notes.
- A later point seems to lean on it, with words such as "however" or "with it".

Then the model is asked whether the rest would confuse or mislead without the dropped point. Anything but a clear yes to showing it blocks the answer.

**That last check is weak, so don't rely on it alone.** On 2026-12-25 we tried two free models on ten new cases that code had let through. Both rightly showed all five harmless ones. Of the five that should have been blocked, Gemma 4 12B blocked three and the smaller E4B two. Both let through an answer that David killed Goliath after losing the verse that names someone else. Both also missed a lost remark that a view was only Aquinas's own, so code now blocks on words such as "opinion". We have not tried Gemma 4 26B on this.

Code does more. In our saved test answers there are 466 points that could each be the one that is lost. Code blocks 340 of those and leaves 126 to the model.

The model decides whether the passages cover the question: `full`, `part` or `none`. With `none` and `part`, a fixed sentence says so, and with `none` nothing else is shown. The sentence for `part` is also shown if the model says `full` but still names something missing, as it did in 10 saved replies.

A point may also quote one of our notes. It is then shown as our note, with the source the note names, because its words are our summary.

**Danger:** the model decides whether the person may need help from someone, and we then show a fixed sentence above anything else. It never writes that itself, because it could give wrong advice or an invented phone number. If the question itself has words such as "want to die", code always shows the sentence whatever the model says. That list can miss some wordings too. At first E4B noticed only two of four emergencies we made up, against three with the old instructions, where it wrote the sentence itself. Now it decides this before anything else, and noticed those four and four more. It raised no false alarm on eight ordinary questions. The instructions were changed after reading its replies, so this isn't a clean test, and it can still miss some. If the search finds nothing, the model isn't asked at all, and only those words bring up the sentence. An app should show where to get help without relying on this.

**What this can't catch:** an answer about Protestants that quotes a canon of Trent and doesn't use the general note about them, though it is shown, a dropped point that mattered when the model says it didn't, an exception without a limiting word that the model adds only on its second try, a real quote with a wrong conclusion drawn from it, a view Aquinas reports only to reject, a model that thinks the passages cover a question when they don't, or a person in danger whom the model overlooks. Only reading the answers shows that.

### Answer results so far

**The second clean test.** On 2026-12-26, after the fixes below, we ran Gemma 4 26B once on 40 new questions, in `answer_questions_2.toml`. The founder approved them, and the AI that changed the code didn't see them until the changes were merged. The library covers 21 in full, 7 in part and 12 not at all. The host and settings were the same as in the first test, with thinking off. The library now also has Baltimore Catechism No. 3 and the Council of Trent.

| | Gemma 4 26B |
|---|---|
| Declined, when the library has no answer (12) | 12 |
| Answered, when the library has all or part (28) | 24 |
| Said "part", when it has only part (7) | 5 |
| Answered from a right passage, when search found one (24) | 23 |
| Answers that would mislead, found by reading | 1 |
| Answers with a made-up statement, found by reading | 0 |
| Answers with a point left out, because its quote was wrong | 1 |
| Middle time for a question | 1.1 s |

**Don't compare these numbers closely with the first test.** The questions are different, and so are the library and the code.

**What reading the answers found:**

- **One answer gives an old rule as if it still held.** Asked "Can I marry my second cousin?", Gemma said that it is unlawful without a dispensation, as the Baltimore Catechism does. Our note on that passage says such a marriage "is no longer barred". The note is shown under the answer, but Gemma never used it, though it is told to. A reader who stops at the first lines gets the wrong answer. At the time, no code checked for this. Now it does (see "Our note passed over" below). The answer on who can confirm also opens with the old rule, but does give our note, as its fourth point.
- **Search caused three of the four missing answers.** It didn't find the monstrance, the end of the story of Solomon and the two mothers, or the verse on tattoos.
- **Gemma was too careful once.** Asked about betting on sports, it declined, although it had Aquinas on winnings from games of chance.
- **Three answers are thin or wander.** The one on the Red Sea never says how the sea was divided, because search didn't find that verse, and it still claims to be full. The one on Saint Paul has only two points. The one on clothes and makeup opens with a point about something else, and says that the passages don't mention makeup. The library does, but search didn't find that reply by Aquinas.
- **One answer leaves out the milder case.** On flattering someone to get what you want, it gives Aquinas's view of when that is a mortal sin. It leaves out the end of the same passage: flattering only to please, to avoid some evil, or "to acquire something in a case of necessity" is venial.
- **Four points blur Aquinas a little.** One says that derision is "a grievous sin", where Aquinas says that only of treating a person as worthless. It clashes with the answer's own first point, that making fun of a slight defect is venial. One, on jokes, says "indecent words or deeds that are injurious", where Aquinas has indecent words or deeds, *or* injurious ones. One says that flattery can be "more grievous" without saying than what, which is quarreling. One, on dressing up from vanity, leaves out the stronger case just before it, dressing to provoke lust.
- **Two answers claim to be full while naming something they don't cover.**
- **The source isn't always named in the sentence.** 23 of the 82 points don't say whose words they are. The citation is always shown under them.
- **The mistakes we fixed didn't come back.** There were no fragments, and no point credited a note or an editor to the wrong source, though one speaks of "a library note in the Baltimore Catechism", which is loosely put. No question tested two people with the same name. On two questions the second try, which is shown the library's own words, was needed. The second cousin answer then had a real quote, but was still misleading. The other lost a point it could do without.
- **One claim is unchecked.** The answer on scapulars says that the brown one gives "the greatest indulgences and privileges", without saying that this is from the Baltimore Catechism. Our library has no note on it, and we have not checked whether it still holds.

An AI read the answers, a second AI checked the reading, and neither is a theologian. Every reply is in `results/answers-2026-12-26/`. These 40 questions are now used up too.

**The first clean test.** On 2026-12-25 we ran two open models once on 40 new questions, in `answer_questions.toml`. The founder had looked them over. After a separate check of the list, we reworded one question, changed two from `none` to `part`, and corrected some of the passages listed. The library covers 19 questions in full, 9 in part and 12 not at all. Both models ran at full precision on the same host, with the same search results and instructions.

| | Gemma 4 26B | Qwen4 35B | Gemma, thinking on | Qwen4, thinking on |
|---|---|---|---|---|
| Declined, when the library has no answer (12) | 12 | 12 | 12 | 12 |
| Answered, when the library has all or part (28) | 25 | 26 | 26 | 27 |
| Said "part", when it has only part (9) | 6 | 7 | 7 | 8 |
| Answered from a right passage, when search found one (26) | 23 | 24 | 25 | 25 |
| Answers with a wrong or made-up statement, found by reading | 1 | 2 | 0 | 4 |
| Answers about the wrong Joseph | 1 | 1 | 0 | 1 |
| Answers too broken to read | 0 | 0 | 1 | 0 |
| Words written in all | 2,083 | 3,811 | 2,238 | 4,205 |
| Middle time for a question | 1.7 s | 2.1 s | 20 s | 3.3 s |
| Cost of all 40 | $0.02 | $0.02 | $0.06 | $0.02 |

Thinking off, at temperature 0, is the main comparison. Thinking on ran at temperature 1.

- **Both decline well.** Neither answered a question the library doesn't cover.
- **Neither is clearly better.** Gaps of one or two questions out of 40 can be chance. Qwen4 says more and skipped less. Gemma is about half as long.
- **Some declines were fair.** For "Who decides which saint is the patron of a country?" and "Is it a sin to play violent video games?", the library only comes near the subject. Three of Gemma's missing answers are these two and "Who was the first pope, and how many have there been since?", where it should have named Peter.

**What reading the answers found:**

- **The wrong Joseph.** Asked what kind of man Saint Joseph was, three of the four described Joseph of Arimathea. Search had found him and not Saint Joseph. Gemma named him. Qwen4 without thinking wrote six points and never said that he is a different man. With thinking, it said so at the end.
- **Gemma:** credited our note on today's fast before Communion to Aquinas.
- **Qwen4:** said without a source that the two accounts of Goliath's death have "led to discussion", and called an old Bible editor's note ours.
- **Qwen4, thinking on:** said Aquinas remarks that the two thieves aren't named, which he doesn't, and three times called an old Bible editor's words ours.
- **Gemma, thinking on:** its answer to "What is grace?" was only fragments, such as "Grace is", and our checks let it through. It mostly copies the old wording instead of putting it in plain English.

**Limits.** An AI read the answers, knew which model wrote each, and is not a theologian. The times are for hosted models. Every reply, with the settings, instructions and passages used, is in `results/answers-2026-12-25/`.

**On a MacBook Air** (M4, 32 GB), we ran Gemma 4 26B on 10 of the 40 questions, with the same passages. It ran twice on 2026-12-25, with the same answers both times. It used Google's 4-bit file, compressed to 14.4 GB, in llama.cpp b13368, with thinking off.

- **Time:** 19 seconds in the middle, 10 at the fastest and 45 at the slowest. Loading the model took 8.5 seconds.
- **Memory:** it fits, with about three other apps open. llama.cpp keeps old prompts by default, and that took free memory down to 19%. With `--cache-ram 0` it stayed at 40% or more, at the same speed. We have not tried it with many apps open.
- **Answers were worse than hosted.** Two of the 10 were refused because Gemma didn't copy a quote exactly, and it repeated the same quote when asked to fix it. A third claimed a full answer while saying that the passages don't settle the question. We don't know whether the compressed file or the other software is the cause.

**Fixes since then.** We changed the code and instructions after reading these answers, then tried them on 2026-12-26 with two small free models, Gemma 4 E4B and 12B, on a 4-core cloud machine. The fixes were built on these cases, so this isn't a clean test. The second clean test above is.

| Mistake | What we changed | What we saw |
|---|---|---|
| Fragments | Code refuses a point that isn't a full sentence | It catches all six in the saved answers, and nothing else |
| Our notes mixed up with the sources | Clearer labels, and code refuses the point | It refuses five points in the saved answers, all of them mistakes. In new runs of three of those questions, 12B credited everyone correctly |
| The same bad quote again | The second try is shown the library's own words | With seven saved bad quotes, E4B ended with an answer five times, against two before. One of the five was about the wrong Joseph. Its new quotes were real and fit their points, except that one point, on what God can do, also gives a reason its quote doesn't |
| The wrong Joseph | The instructions say to check who a passage is about | 12B now says that the library doesn't answer it. **E4B still describes Joseph of Arimathea** without naming him |
| Our note passed over | The model is asked about the note, and the reader is sent to it | See below |

- **The name check costs something.** We tried nine made-up questions about people who share a name, or have two. On eight, 12B did as well as before. That includes one it wrongly declined both times, on how Jesus raised Lazarus. It stopped answering one, whether Jesus healed anyone in Peter's family, because the passage calls Peter "Simon". E4B missed that one before too.
- **Our note passed over.** In the second clean test, Gemma 4 26B gave an old rule against marrying a second cousin and ignored our note that it no longer applies. We gave E4B and 12B that answer and eight others that pass over a note that matters, two of them also from that test. Both now put a right point from a note first all nine times, in 14 to 82 seconds each on the cloud machine. On second cousins, 12B itself led with the general rule on degrees, which could mislead someone who stops there. Code now puts the point that shares most words with the question first. That is a rough rule, and can put the wrong one first. We also gave them four answers where the note doesn't matter. Both rightly left out the ones on incense and on confession. On who elects a pope and how people were baptized in the first centuries, both added a true note that nobody asked for. Over the 122 saved answers that still pass our checks, the model is asked about a note five times.
- **What didn't work for that:** showing the model all the passages again. E4B then went back to the passages, and used the note in two of five. Letting it explain a note was worse: 12B said that second cousins may marry *because* they are in the fourth degree, which is false. The instructions now ask for the one sentence of the note that fits best, without reasons, and code refuses that reply. It can't catch every wrong reason. We changed the instructions after reading these replies, so this isn't a clean test.
- **What didn't work:** having the model mark each point that is about someone else with the same name. 12B marked right points too, and lost good answers.
- **Search is part of the Joseph problem.** It finds Joseph of Arimathea and not Matthew 1:19. We have not changed that.

**An earlier trial** ran 16 of the questions in `questions.toml` through Gemma 4 E4B, a small model, on a 4-core cloud machine. It answered 9 of 9 the library covers and declined 6 of 7 listed as not covered. The other was listed wrongly. We changed the instructions after reading those replies, so it only shows that the code works.

To test a model:

```sh
uv run --group rag python rag/evaluate_answers.py --model NAME --out build/answers/NAME.jsonl
```

This uses the older questions in `questions.toml`. For the clean tests, add `--held-out` and `--questions rag/answer_questions.toml` or `--questions rag/answer_questions_2.toml`.

With a paid service, add `--max-cost` in dollars. Without it, the test stops after the first question that costs anything.

## Files

| File | What it does |
|---|---|
| `search.py` | The search itself |
| `embed.py` | The open models that can be used, fixed to an exact version |
| `build_index.py` | Builds the search file |
| `questions.toml` | 100 everyday questions, with the passages that should be found |
| `evaluate.py` | Measures how often the right passages are found |
| `answer.py` | Has a model write an answer, and checks it |
| `prompts/answer.md` | What the model is told |
| `prompts/unused_note.md` | What it is told when its answer passes over one of our notes |
| `prompts/left_out.md` | What it is told when it checks an answer that lost a point |
| `answer_questions.toml`, `answer_questions_2.toml` | Two sets of 40 everyday questions, with how much of the answer the library holds |
| `evaluate_answers.py` | Measures how often a model answers when it should and declines when it should |
| `results/` | Every reply from the answer tests |

## How search works

1. **Find.** Each passage is compared with the question by its words and by its meaning. Three things are compared by meaning: every passage, the pieces of long ones, and overlapping groups of five verses, because one verse is often too short to understand alone. The two rankings are joined, with keywords counting a fifth as much.
2. **Share out.** The *Summa* holds two thirds of the library's words and used to crowd out short answers. Each of its articles now appears once, and the best ten finds from each work go on.
3. **Judge,** only if asked. A second model, Qwen3-Reranker-0.6B, reads the question with each of these and scores how well it answers. That score sets the order and shows when nothing fits.

A citation such as "John 6:54" or "Council of Trent, Session 6, canon 9" goes straight to the top.

Baltimore Catechism No. 3 repeats all of No. 2. Search shows No. 2 for those questions, unless you name No. 3 and the question's number. Question 1344 is the exception and is always searched, because No. 3 adds a sentence to it.

## Search results so far

These tests, and the first answer test above, were run before Baltimore Catechism No. 3 was added. It covers some questions that were marked as not covered, such as the rosary, the Stations of the Cross and purple in Advent. An index built before then doesn't have it, so build it again.

The Council of Trent was added later still, with a line about its canons in `prompts/answer.md`. Only the second answer test has been run with it. Then came the Catechism of the Council of Trent, with a line of its own. No answers have been tested with it, and search only on questions already used (see below). The Scripture references in that catechism's footnotes are in the library, but search and answers don't use them yet.

**The clean test.** On 2026-12-25 we ran 40 new questions once, without changing the search first. The founder had looked them over. 30 have an answer in the library. The numbers are questions with a right passage among the first results, counting the `related` ones. All used EmbeddingGemma 2 on the whole library.

| Search | First | In the top three | In the top ten | Time |
|---|---|---|---|---|
| Keyword only | 9 | 14 | 20 | 10 ms |
| Meaning only | 20 | 24 | 28 | 0.17 s |
| Both, shared out | 18 | 24 | 28 | 0.18 s |
| Both, shared out and judged | 22 | 26 | 30 | 6.5 s |

That was on a 4-core cloud machine. The same questions again on a MacBook Air (M4, 32 GB), with the search file rebuilt there:

| Search | First | In the top three | In the top ten | Time |
|---|---|---|---|---|
| Keyword only | 9 | 14 | 20 | 3 ms |
| Meaning only | 20 | 25 | 28 | 0.03 s |
| Both, shared out | 17 | 24 | 28 | 0.04 s |
| Both, shared out and judged | 22 | 25 | 28 | 3.7 s |

- **Search by meaning clearly beats keywords.** Adding keywords to it made no real difference here, but none of these questions gives a citation or asks for exact wording.
- **Judging helped a little.** It put a right passage first more often, but added only one or two questions to the top three. With 30 questions, that could be chance. It costs about 100 times the time on the MacBook, so it is off by default.
- **The same search can score slightly differently on another machine.** We have not looked into why. Compare results from one machine only.
- **Knowing when there is no answer is not reliable yet.** Of the 10 questions without one, 7 were marked unlikely. It wrongly trusted its results for "Who is the pope right now?", "Can I receive Communion in my hand?" and "What does the Church teach about nuclear weapons?". Of the 30 with an answer, 1 was wrongly marked unlikely.
- **On the MacBook,** building the search file took 29 minutes. The first search after starting took 8 seconds, to load the model, and the first judged one 4 more. Judged searches slowed by about 10% as the laptop warmed up.

These 40 questions are now used up. If the search changes because of them, it needs new ones for another clean test.

**After more texts were added.** On 2026-12-26 we ran the 136 answerable questions of all three question files again, on the cloud machine. All had been used before, so this only compares versions of the search. The lists of right passages were written before the Catechism of the Council of Trent was added, so a right passage from it doesn't count.

| Both, shared out | First | In the top three | In the top ten |
|---|---|---|---|
| Before that catechism, two results for each text | 79 | 109 | 118 |
| With it, two results for each text | 76 | 108 | 115 |
| With it, one result for each text | 76 | 109 | 119 |
| With it, nothing promised | 76 | 109 | 121 |

Each text is promised some of the ten results, so that a long one can't crowd out the short ones. With five texts, two each already filled all ten places, and one each would have found 121 instead of 118 even then. We now promise one each. We picked that from eight settings tried on these same questions. Promising nothing did slightly better still, but one each protects the short texts, and that is why we chose it. From two to one, five questions gained a right passage in the top ten and one lost it. The differences are small and could be chance.

**The questions we built with.** We changed the search after seeing it fail on the first 60 questions, so these numbers flatter it. 50 have an answer.

| Search | In the top three | In the top ten |
|---|---|---|
| Keyword only | 25 | 33 |
| Both, shared out | 40 | 45 |
| Both, shared out and judged | 43 | 46 |

- **Knowing when there is no answer:** all 10 questions without one were marked unlikely, and so were 3 of the 50 with one. The cutoff was chosen on these same questions.
- **Still missed:** "What does the Bible say about worrying?", because the old translation says "solicitous", and three others.
- **An earlier version** only tied with keywords, 12 to 12, on 16 questions it had not seen.
- **The other model for meaning did about as well.** On a quarter of the library, Qwen3-Embedding-0.6B found 32 of 34 and EmbeddingGemma 2 found 31. EmbeddingGemma was chosen because it is smaller and about twice as fast to index.
