# How Baltimore Catechism No. 3 was checked

No. 3 holds all 421 questions of [No. 2](../baltimore-2/work.toml), and 979 more that Thomas L. Kinkead wrote for older students. We compared the digital copy with two printings:

- **[Benziger, 1921](https://archive.org/details/catechismofchris00unse)**, the edition named in the record. The scanned copy was printed in 1922 or later, because it names Pius XI.
- **[A 1974 reprint](https://archive.org/details/baltimorecatechi0000thom_t8x3)** of the same pages, by TAN Books. The Internet Archive also dates it 1921. Its answers on fasting were rewritten, and Project Gutenberg's copy follows it.

## The rule for changes

The 1921 printing wins, in words, capitals and punctuation, unless it has a plain misprint. That gives 106 corrections in 92 questions, listed in [corrections.toml](corrections.toml) with the printed page.

- **Later wording is gone.** The answers to questions 901, 905, 906, 907, 1338, 1339, 1341 and 1344 had later fasting rules. We don't know who holds rights in them. They are replaced by the 1921 answers and are not kept in our files.
- **The largest slip** was in question 1094, which had lost the words "in honor of the Blessed Virgin; the red". That left four of the "five scapulars", and gave the brown one the red one's meaning.
- **Six misprints that both copies share are corrected:** "prophesy" for "prophecy" in question 60, "rules" for "rulers" in 551, "pretented" in 746, "jealously" for "jealousy" in 1089, "make be broken" for "may be broken" in 1146 and "book" for "books" in 1287.
- **We keep the digital copy's words where the 1921 printing has a misprint,** such as "god" for "God" in question 477, "ours sins" in 755, "Churh" in 1121, "give to Moses" in 1133 and "others of" for "others or" in 1284. We also keep its punctuation where worn type has lost a mark, such as the full stop at the end of 426.
- **Two ways of writing a word are left alone:** "can not" and "cannot", or "any one" and "anyone".

## What was done

- A computer compared all 72,000 words with two machine readings of the 1921 page images, the Internet Archive's and our own, and one of the 1974 reprint. We looked at the page image where a difference was in doubt.
- After the corrections, a second script compared each question again and looked for lost words. It found the slip in question 1094.
- Eight pages picked at random (47, 52, 93, 94, 141, 166, 187 and 210, about 2,000 words) were then read against the page images, with no errors found in our text. With a sample this small, a few errors may remain elsewhere.
- A separate AI review compared the text again with its own machine reading of the 1921 pages. It found no lost phrases, but found the misprint in question 1146 and a missing word in 556.
- The 421 questions shared with No. 2 were compared with our No. 2.

## What to know

- **Two pages are missing from the 1921 scan.** Pages 110 and 111 hold the end of question 545 and questions 546 to 556. We could only compare them with the 1974 reprint, which we know was altered elsewhere. We found no sign of a change there. Questions 547 to 549 also match No. 2.
- **`also_in` gives a question's number in No. 2.** The wording is the same or nearly so. The two printings differ in small ways, such as "nearly" and "over nineteen hundred years ago" in question 356. Only question 1344 says more: No. 2 leaves out its sentence on Fridays.
- **Kinkead's 979 questions are not the council's.** His preface calls them "only a development of its meaning".
- **The book has a gap of its own.** Question 684 leaves out that holy chrism is also used at Confirmation. Question 677 says it.
- **The notes are not complete.** We read all 979 added questions for passages that later law or teaching has changed, and wrote notes only where we had opened the source. Among the subjects without a note are sins reserved to the bishop or the pope (730 to 732), the changing parts of the Mass (933), head coverings (1051), the pope's temporal power (539 to 541) and the date of Adam (345). The notes on Communion in the hand, vestments and colors use the 2003 edition of the missal's instruction for the United States. We have not checked a newer one.
