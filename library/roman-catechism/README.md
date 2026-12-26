# How the Catechism of the Council of Trent was transcribed

The Catechism of the Council of Trent, also called the Roman Catechism, was written for parish priests and issued by Pius V in 1566. This is the English translation by John A. McHugh and Charles J. Callan, two Dominicans, published in 1923. We found no digital copy that is free to republish, so we made our own from the page images of [the 1923 book](https://archive.org/details/catechismofcounc0000jose).

## The rule for changes

The 1923 printing wins, in words, capitals and punctuation. [source/catechism.md](source/catechism.md) keeps its misprints, and [corrections.toml](corrections.toml) puts ten places right.

- **Nine are single wrong or misspelled words,** such as "venial vins" for "venial sins" (page 314).
- **One is a lost line.** On page 30 the printer left out the middle of Wisdom 11:26. We added it from the Douay-Rheims Bible in this library, in square brackets. No other words in the text are ours.

## What was done

- We read every page image by machine and compared the result with the Internet Archive's own reading. Where they differed, we looked at the image.
- We then compared our text with another copy of the same translation on the web. That copy can't be republished, so it was used only to point to likely mistakes, and the page image settled each one. No passage of the book was missing.
- Every word that isn't in a word list, every heading and the pairing of quotation marks were checked too.
- We checked the text of the footnotes against the page images. 74 footnote marks that the machine missed were placed by eye.
- Eight pages picked at random (24, 62, 304, 433, 499, 515, 533 and 547) were then read against the page images. The words were all right. Two slips in punctuation and two misplaced footnote marks were found and fixed.
- **A separate AI review then found that 63 semicolons were missing.** The book sets a space before its semicolons, and one of our steps had deleted signs that stood apart from a word, as if they were specks. We corrected that step and compared the punctuation after every word with both machine readings again. In all, 65 semicolons and 13 other slips in punctuation were put right, such as a lost question mark on page 172 and commas that should have been full stops on pages 42, 160, 346 and 396.

A few errors probably remain, most likely in punctuation, in the numbers inside footnotes and in where a footnote mark stands. A sign that both machine readings got wrong would not have shown up in the comparison.

## What to know

- **It is not the council.** The council asked for this catechism, but its words are not canons or decrees. Those are in [the Council of Trent](../trent/README.md).
- **A passage is the text under one heading.** The headings are the 1923 book's. Its id has the chapter and a running number, such as `roman-catechism/sacraments/baptism/31`.
- **There are two kinds of footnotes.** Numbered ones are mostly Scripture references. Lettered ones are the translators' remarks and references, many of them to the Code of Canon Law of 1917, which the Code of 1983 replaced. Marks start again on each page, so each footnote has its page.
- **Some footnotes look wrong in the book,** and we kept them as printed. Examples are "Ps. clx. 5" on page 459, "Job xxvi. 77" on page 247 and "lxci. 9" on page 191. On page 195 the references to James and Galatians look swapped, and so do those to John and Luke on page 533. Page 6 uses note 22 twice.
- **A stray dot** after "it becomes a" on page 151 was left out as a speck.
- **We kept one doubtful sentence** on page 10, "Thus is the Gospel ... to be explained", where "is" may be a misprint for "if".
- **Some things on the page are lost:** italics, which mark most Bible quotations, and small capitals. Headings in small capitals are in title case, and a few printed on two levels are joined with a colon.
- **Left out:** the translators' introduction, their plan of sermons, the appendices and the index.
- **The notes are not complete.** There are 51, on 141 passages, for places where later law or teaching differs and we opened the later source. Among the subjects without one are lending at interest, where the book has a translators' remark of its own, public penance, the purposes of marriage and just war.
