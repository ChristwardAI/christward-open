# 0004: How the document library works

Status: accepted

The founder approved this design on 2026-12-24. The [library](../../library/README.md) holds what is built so far. This is a plain reading of the rights questions, not legal advice.

## Decided

| Question | Decision |
|---|---|
| Who is it for first? | Our own RAG system and other developers. A reading site for the public comes later, built from the same files |
| What goes in first? | The Baltimore Catechism No. 2, then the Douay-Rheims Bible, then the *Summa Theologiae* |
| Where does it live? | In this repository. Released copies go on Hugging Face, once the founder approves an upload |
| How do we handle old texts that no longer match Church teaching or law? | Keep the text unchanged and attach a visible note that cites the later source |

## Who it is for first

| Option | For | Against |
|---|---|---|
| **Our RAG system and developers** | Small to build. Forces clean citations, which everything else needs | Ordinary readers get little at first |
| Public readers | Useful to Catholics directly | Needs a designed site with search. Free sites already offer these texts |
| Both at once | Nothing waits | The most work before anything can be checked |

The files are the same either way, so this only decides the order. Once released on Hugging Face, the texts can also be [searched in the browser](https://huggingface.co/docs/hub/en/data-studio) there.

## What goes in first

| Order | Work | What we found |
|---|---|---|
| 1 | Baltimore Catechism No. 2 (1885) | [Project Gutenberg's file](https://www.gutenberg.org/ebooks/14552) has all 421 questions, numbered with no gaps, but [several answers were changed in later reprints](#check-every-file-against-an-old-printing). Small enough to test every step |
| 2 | Douay-Rheims Bible, Challoner revision (1749-1752) | [Project Gutenberg's file](https://www.gutenberg.org/ebooks/1581) has a [near-identical copy](https://www.gutenberg.org/ebooks/8300) that we inspected. It has all 73 books and about 35,800 verses, but a quick scan found 86 places where the verse numbering breaks. Some are typing errors in the file, so each needs checking. The file also says it draws on several Challoner editions, so it will differ from any one printing |
| 3 | *Summa Theologiae*, English Dominican translation | Project Gutenberg has Parts [I](https://www.gutenberg.org/ebooks/17611), [I-II](https://www.gutenberg.org/ebooks/17897), [II-II](https://www.gutenberg.org/ebooks/18755) and [III](https://www.gutenberg.org/ebooks/19950), with over 2,600 articles. They very likely follow the 1947 printing |

Strong candidates after that are the Council of Trent (Waterworth's translation, 1848) and the encyclicals of Leo XIII (Benziger, 1903), which include *Rerum Novarum*. Both have scans at the Internet Archive that a computer has read with many errors, so they need more cleaning. The Archive's [terms](https://archive.org/about/terms) also grant access for "scholarship and research purposes only", so before publishing text taken from its scans we find another source or ask. On 2026-12-25 the founder chose to publish [our own transcription](../../library/roman-catechism/README.md) of one of its scans, the Catechism of the Council of Trent of 1923, although some doubt remains. These works matter because the first three are Scripture, a catechism and a theologian, with no council or papal documents.

**The gap to be honest about.** Nothing here is newer than the 1920s. The library will not contain Vatican II, the current Catechism or current canon law, so it can't be the only basis for answers about what the Church teaches today. The RAG system must say when its sources don't cover something.

### Rights

In the United States, works published in 1930 or earlier [are in the public domain](https://cspd.law.duke.edu/publicdomainday/2026). The cutoff moves forward a year every 1 January. We have not checked other countries, and will say so.

- **Catechism and Bible:** the works are far older than that, but a digital copy can contain newer wording, as shown below.
- **Summa:** the translation came out in volumes from the 1910s and 1920s, but was reprinted in 1947. Project Gutenberg's text very likely follows 1947: its title says "From the Complete American Edition", and [another copy by the same typist](https://ccel.org/ccel/aquinas/summa.i.html) names that printing. We don't know if the 1947 copyright was renewed. Two stretches compared with old printings (II-II, qq. 171-189, and III, qq. 27-59) match on about 90% of four-word phrases, and scanning errors explain at least some of the rest. **No part goes in until it is checked against a printing from 1930 or earlier.** Words the transcriber added in brackets are in no printing, so they are logged or removed. (The check later found that most brackets in Part III are in the old printings, so those stay.)
- **Project Gutenberg:** its [license](https://www.gutenberg.org/policy/license.html) allows public-domain text to be reused freely in the United States if every reference to Project Gutenberg is removed from it. We strip its header and license from the text, and credit it as the source in the record, which its [permissions page](https://gutenberg.org/policy/permission.html) allows. It [restricts automated downloads](https://gutenberg.org/policy/robot_access.html), so we download each file from its site once and keep it.

### Check every file against an old printing

Project Gutenberg's catechism looks like the 1885 text, but it follows a later reprint. Its answer on fasting before Communion (No. 2, q. 257) says one hour, and a note in the file says the answer was "changed in the 1977 printing". An old [Benziger printing](https://archive.org/details/catechismofchris0000vari) says "from midnight". Questions 254, 256 and 258 were changed too. The printing itself is undated. Its latest copyright notice is 1898, but two answers (questions 389 and 403) seem to have been altered after the 1917 Code of Canon Law. The file for [No. 3](https://www.gutenberg.org/ebooks/14553) has the same kind of change when compared with a [1921 printing](https://archive.org/details/catechismofchris00unse).

A newer passage could be under copyright, and it would be wrong to present it as the 1885 text. So for every work:

- We name one printing as the edition we are copying. It was published in 1930 or earlier, or carries no later copyright notice.
- We compare the whole digital file with a scan of that printing by computer, then look at the page image for each real difference. If the scan's own machine-read text is poor, we read the page images again with better software.
- The old printing wins. Newer wording is replaced and logged. If we don't know who holds rights in it, the log says where it was but leaves the words out.
- For the Bible, a word is replaced only where a second old printing agrees with the first, because the first has misprints of its own. Where both have lost words that the Latin and an older printing keep, we keep them too. [The check](../../library/douay-rheims/README.md) explains this.
- For the *Summa*, a word is replaced only where no old printing we could read supports the digital copy. Its volumes came out in more than one edition, and the digital copy often follows the later one. [The check](../../library/summa/README.md) explains this.

### Why not reuse CatholicCorpus

[CatholicCorpus](https://huggingface.co/datasets/CatholicCorpus/catholiccorpus-text) already offers 47,407 text files. We should not copy from it:

- It includes modern Vatican documents that its own page says are under copyright.
- It is plain text files, with quality its page says varies widely, and without the edition and passage records we need.

It is a useful list of what exists. We go to the original source for each text instead. A [smaller Douay-Rheims dataset](https://huggingface.co/datasets/k-mktr/douay_rheims_en) has verse ids, but its page lists 66 books, while the Catholic Bible has 73.

What ours adds is small and careful: a known edition, recorded rights, a stable id for every passage, and notes on what has changed.

## How a text is stored

Each work gets a folder in `library/`:

| File | What it holds |
|---|---|
| `work.toml` | The record described below |
| `source/` | The downloaded text, without the distributor's header and license, or later wording whose rights are unknown |
| `passages/` | One line per passage, made from the source by a script |
| `repairs.toml` | Only for the *Summa*: slips that hide where a passage starts, put right before the text is split |
| `corrections.toml` | Every change to the source text: the old words, the new words and the printed page that proves it |
| `notes.toml` | Notes on passages that need context |

**The record** holds the title, author, translator, edition, publication date, language, kind of work (such as Scripture, catechism or theologian), rights and the reason for them, and the country those rights apply to. It keeps the printed edition separate from the digital copy: where the file came from, when it was downloaded, and its fingerprint. A fact we can't find is written as `not stated`, never guessed.

**Nobody edits passages by hand.** The script rebuilds them, and a test fails if they don't match. So every change to a sacred or historic text can be seen and reversed.

## How passages are cited

A passage is the smallest unit people already cite, and its id never changes or gets reused:

| Work | Passage | Example id | Shown as |
|---|---|---|---|
| Baltimore Catechism No. 2 | Question and answer | `baltimore-2/86` | Baltimore Catechism No. 2, q. 86 |
| Douay-Rheims | Verse | `douay-rheims/matthew/16/18` | Matthew 16:18 (Douay-Rheims) |
| Summa | One part of an article: an objection, the "on the contrary", the main answer or a reply | `summa/3/27/2/answer` | *ST* III, q. 27, a. 2, answer |

- **Objections are labeled.** Aquinas states views he then rejects. Quoting one as his teaching would be a serious error, so the label is part of the id.
- **Old names stay, with modern ones added.** The Douay-Rheims says "Josue" and "1 Paralipomenon", and numbers many Psalms differently. Records also carry the modern name and number, so searches find both.
- **Notes by editors are separate passages**, so Challoner's comments are never mistaken for Scripture, or a translator's note for Aquinas.

## Texts that are out of date

Old books can mislead even when copied perfectly. We found these by opening the texts:

| Passage | What it says | Later source |
|---|---|---|
| *Summa* III, q. 27, a. 2 (and I-II, q. 81, a. 3) | Mary was cleansed of original sin after she received her soul. The second passage says everyone but Christ contracts it | Pius IX, *Ineffabilis Deus*, 8 December 1854, "The definition": she was preserved from it from the first instant of her conception. Defined dogma |
| Baltimore Catechism No. 2, q. 257, in the old printing | The fast before Communion starts at midnight | *Code of Canon Law* (1983), can. 919 §1: at least one hour, with exceptions for the elderly, the sick and their carers (§3). Discipline |

Each note gives the later source, its authority level and a review status, and travels with the passage so the RAG system sees it. The Vatican texts are cited by name, without links or quotes.

**We will not find them all.** We start with known cases and look for more by topic. The library says on every work that a passage without a note has not necessarily been cleared. Authority levels apply to claims, not to whole books, so we do not stamp one level on a work.

## Where it lives

| Option | For | Against |
|---|---|---|
| **This repository, with released copies on Hugging Face** | Free. Every correction is reviewed in a pull request. Hugging Face is where developers look | Adds about 20 MB of source text, plus the passages made from it |
| Hugging Face only | One home | Changes are harder to review |
| A database or search server | Fast search | Costs money and upkeep before anyone needs it |

The [license decision](0001-licenses.md) covers our notes and records. The texts themselves stay in the public domain.

## The first version

Version 0.1 is done when:

- All three works are in, each with a complete record.
- Tests confirm that ids are unique, every expected book, question and article is present, passages match their source, and no distributor text is left over.
- Each work has been compared with its old printing, as described above.
- A random sample from each work has then been checked by eye against the scan, and the error rate is published.
- The known out-of-date passages have notes.
- A separate reviewer has checked the rights and the notes.

Each work is its own pull request. The catechism goes first, with the format and the tests, so the design can still change cheaply.

Not in 0.1: a reading site, a search service, AI search data (embeddings), other languages and copyrighted texts. The website is not touched.

## Keeping it apart from the benchmark

The two can be built side by side. Two rules keep them honest:

- Nothing from the private questions repository enters the library, and texts and notes are never chosen by looking at the questions. Otherwise our RAG system would be tested on material picked to match the test. Both may use the same Church sources.
- The library does not hold back the benchmark. It is only needed later, when we test models with RAG.
