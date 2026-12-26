# Document library

Catholic texts with recorded sources and rights, split into passages that can be cited. [How the document library works](../docs/decisions/0004-document-library.md) explains the design.

| Work | Passages | Text compared with |
|---|---|---|
| [Baltimore Catechism No. 2](baltimore-2/work.toml) | 421 questions and answers | An old [Benziger printing](https://archive.org/details/catechismofchris0000vari), undated, probably later than 1917 |
| [Baltimore Catechism No. 3](baltimore-3/work.toml) | 1,400 questions and answers, including all 421 of No. 2 | The [Benziger edition](https://archive.org/details/catechismofchris00unse) of 1921 |
| [Douay-Rheims Bible](douay-rheims/work.toml) | 73 books and 35,804 verses, with 3,174 other passages such as notes and summaries | The [John Murphy printing](https://archive.org/details/holybibletransla00balt) of 1914, and another of about 1912 |
| [*Summa Theologica*](summa/work.toml) | 512 questions and 2,669 articles, in 24,391 passages | [London printings](summa/README.md#the-printings) of 1916 to 1929 |
| [Council of Trent](trent/work.toml) | 131 canons, 209 chapters and 72 other passages from all 25 sessions | The [Dolman printing](https://archive.org/details/TheCanonsAndDecrees) of 1848 |
| [Catechism of the Council of Trent](roman-catechism/work.toml) | The whole catechism, in 1,024 passages with 2,217 footnotes | Our own transcription of the [Wagner printing](https://archive.org/details/catechismofcounc0000jose) of 1923 |

These are historic texts. Church law and practice have changed since they were written, and a passage without a note has not necessarily been checked against current teaching. The notes were written and checked by AI, not by clergy or a theologian. They have no religious authority.

## Files

| File | What it holds |
|---|---|
| `work.toml` | Title, edition, digital copy, rights and what was left out |
| `source/` | The downloaded text, without the distributor's header and license, or later wording whose rights are unknown. For the Catechism of the Council of Trent, our transcription, with the misprints of the book. Do not edit it |
| `corrections.toml` | Each place where the digital copy was changed to match an old printing, with the page that shows it |
| `repairs.toml` | For the *Summa*, Baltimore Catechism No. 3 and the Council of Trent: slips in the digital copy that are put right before the text is split |
| `notes.toml` | Notes on passages that a later source changes or completes |
| `passages/` | The result, one passage per line. The Bible has one file per book, and the *Summa* one per part. Made by the script, so do not edit it |

After changing any of the other files, rebuild the passages and run the tests:

```sh
uv run python library/build.py
uv run pytest
```

## A passage

| Field | Meaning |
|---|---|
| `id` | Permanent id, such as `baltimore-2/257` |
| `label` | The citation to show people |
| `section` | Where the passage is: the lesson (with no number for the prayers at the front of No. 3), or the book and chapter with the modern book name and Psalm number, or the part, question and article with their titles, or the council's session, when it was held, the decree and the chapter's title, or for the Catechism of the Council of Trent the part, chapter, headings and printed pages |
| `question`, `answer` | A Baltimore Catechism passage's text, with corrections applied |
| `also_in` | For a question of Baltimore Catechism No. 3 that is also in No. 2, its id there |
| `text` | The text of a passage from the Bible, the *Summa*, the council or its catechism, with corrections applied |
| `footnotes` | For the Catechism of the Council of Trent: each footnote's mark, page and text. Numbered ones are mostly Scripture references, and lettered ones are the translators' |
| `kind` | What the passage is, listed below for [the Bible](#scripture-and-the-editors-words), [the *Summa*](#aquinas-and-the-views-he-answers) and [the council](#the-councils-teaching-and-what-it-condemns) |
| `about` | For the council: `doctrine`, `reform` (rules for the Church's life) or `procedure` (the council's own business) |
| `heading` | A heading printed just above a Bible passage, if there is one |
| `after` | For a footnote in the *Summa*, the words it follows |
| `corrected` | True if a correction changed this passage |
| `notes` | Context to show with the passage. Each note has a source, an authority level and a review status |

Always show a passage's notes with it. Without them, some passages give rules that no longer apply.

## Scripture and the editor's words

The old Bible mixes Scripture with an editor's comments. Each passage says which it is:

| `kind` | Whose words | Example id |
|---|---|---|
| `verse` | Scripture | `douay-rheims/matthew/16/18` |
| `title` | The Bible text's own unnumbered lines, such as "Alleluia." | `douay-rheims/psalms/110/title` |
| `prologue` | The prologue of Ecclesiasticus and the preface of Lamentations | `douay-rheims/ecclesiasticus/prologue` |
| `editor-note` | The editor | `douay-rheims/matthew/16/18/note` |
| `chapter-summary` | The editor | `douay-rheims/matthew/16/summary` |
| `introduction` | The editor | `douay-rheims/matthew/introduction` |

Never quote the editor's words as Scripture. Ids use the old book names and Psalm numbers.

[How the Douay-Rheims Bible was checked](douay-rheims/README.md) has the method, the results and the known gaps.

## Aquinas and the views he answers

An article in the *Summa* starts with views that Aquinas goes on to answer. Each passage says which part it is:

| `kind` | What it is | Example id |
|---|---|---|
| `objection` | A view Aquinas answers. **Never quote it as his** | `summa/3/27/2/objection-1` |
| `on-the-contrary` | Usually an authority quoted against the objections, and not always his own view | `summa/3/27/2/on-the-contrary` |
| `answer` | His own answer | `summa/3/27/2/answer` |
| `reply` | His reply to an objection | `summa/3/27/2/reply-1` |
| `introduction` | The opening of a part or question | `summa/3/27/introduction` |
| `editor-note` | The translators or the editor, not Aquinas | `summa/1/5/6/title/note-1` |

The parts are written `1`, `1-2`, `2-2` and `3` in ids.

[How the Summa was checked](summa/README.md) has the method, the results and the known gaps.

## The council's teaching and what it condemns

| `kind` | What it is | Example id |
|---|---|---|
| `canon` | A condemnation. **What follows "saith" is condemned, but what follows "denieth" is the council's teaching.** Never quote it without "let him be anathema" | `trent/6/justification/canon-9` |
| `chapter` | The council's own teaching, or a rule if `about` is `reform` | `trent/6/justification/chapter-7` |
| `introduction` | The words before a decree's first chapter or canon | `trent/6/justification/introduction` |
| `decree` | A decree without chapters, a pope's bull, or closing words | `trent/25/purgatory` |

Ids start with the session. A session often has both teaching and reform, each with its own chapter 1.

[How the Council of Trent was checked](trent/README.md) has the method, the results and the known gaps.

## How the catechisms were checked

[How the Catechism of the Council of Trent was transcribed](roman-catechism/README.md) has the method, the results and the known gaps.

[How Baltimore Catechism No. 3 was checked](baltimore-3/README.md) has the method, the results and the known gaps. For No. 2:

- A computer compared all 421 questions and answers with the page images of the old printing. The differences it reported were reviewed, and unclear places were looked at on the page image.
- Four pages picked at random (12, 30, 53 and 59, about 790 words) were then read against the page images, with no errors found.
- A separate reviewer repeated the full comparison and found seven small differences that the first one had missed, in questions 3, 92, 93, 177, 224 and 349. They are now corrected. A few more may remain.
- The old printing is not the 1885 text throughout. It says "third degree" in questions 389 and 403, where an 1891 book that prints the same catechism says "fourth degree". We keep the old printing's words.
- The right edge of some scanned pages is cut off. In questions 8, 115, 120, 158, 165 and 295 a comma or a short word there could not be confirmed.
- Long dashes are written as `--`, as in the digital copy.
