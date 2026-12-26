# How the Douay-Rheims Bible was checked

The digital copy draws on several editions, so it does not match any one printing. We compared it with two old ones:

- **[John Murphy, Baltimore, 1914](https://archive.org/details/holybibletransla00balt)**, the edition named in the record.
- **[A printing from Sioux City, Iowa](https://archive.org/details/holybibletransla00soui)**, whose approvals run from 1911 to 1912.

## The rule for changes

The words of the digital copy are changed only where both old printings agree against it. Where the 1912 printing supports the digital copy, we keep the digital copy's words, because the 1914 printing has misprints of its own. In Joel 2:25 it says "the ears which the locust" for "the years", and in John 6:17 it leaves out "not". Those places are listed [below](#places-we-kept).

The two printings are related, so they can share a mistake. We keep the digital copy's words where both printings lose or change words that the Latin and an older Douay-Rheims printing have. That is so in three places we know of:

| Verse | Our text | Both printings | Why |
|---|---|---|---|
| Exodus 32:9 | I see that this people | See that this people | The Latin has "Cerno quod", and the Bibles of 1821 and 1858 have "I see that" |
| Hebrews 11:9 | the land of promise, as in a strange country, dwelling | the land, dwelling | The Latin has "in terra repromissionis, tamquam in aliena", and the Bibles of 1821, 1844 and 1858 have the phrase in slightly different words |
| Daniel 14:2 | six vessels of wine | sixty vessels of wine | The Latin has "vinique amphorae sex", and Challoner's 1750 edition has "six" |

This refines the design's rule that the old printing wins.

## What was done

- A computer compared all 890,000 words of the verses with five machine readings of the 1914 text and one of the 1912 text. We looked at the page image for 561 unclear differences.
- The result is 1,183 corrections in 1,140 passages. Each one is in [corrections.toml](corrections.toml) with its page. For about 50 of them the page could not be matched exactly and may be off by one.
- After the corrections, the comparison was run again to catch what was missed.
- We then picked 100 verses at random (2,434 words) and read each against the 1914 page image. None had an error in its words. Two differ from the 1914 printing on purpose: 1 Esdras 3:4 and Proverbs 4:24, both listed below. With a sample this size, up to about 3% of verses could still have an error.
- A separate reviewer (also AI) compared every verse again, and lined up 300 more random verses (7,492 words) with the machine readings, opening page images for doubtful places. The 300 had no word errors. The full comparison found four verses to correct, in Genesis 38:30, Leviticus 27:21, Job 10:9-10 and Lamentations 5:22, and they are corrected.
- **A second comparison looked for dropped and swapped words.** The first one could miss a word that was missing from our text, or a single word swapped for another. A new script lined up every verse, chapter summary, note and introduction with the same machine readings and listed each word that differed. Where the 1912 printing and at least one reading of the 1914 printing agreed against us, we checked the wording, on the 1914 page image where there was doubt. A separate reviewer (also AI) then found five words it had missed, three of them "O" or "a", so we ran it again without skipping one-letter words and compared each of the editor's pieces on its own. In all this gave 61 more corrections: 20 in verses and 41 in the editor's summaries, notes and introductions. The largest was in Exodus 18:10, where our text had lost "the Egyptians, who hath delivered his people out of the hand of". Most of the others are one word.

## What to know

- **Only words were compared.** Punctuation and capital letters stay as in the digital copy. They differ from the 1914 printing in about 16,000 places.
- **A few spellings may remain.** Some words split at the end of a line, such as "laughing-stock", don't show if they have a hyphen.
- **The old printings are shorter in some verses.** They leave out words the digital copy had, such as "and shout together to the Lord and to Gedeon" in Judges 7:18. We follow the printings, and the words left out are in `corrections.toml`. Judges 7:18 is a judgment call: the Latin has those words, but most printings back to 1821 leave them out.
- **Some words sit in a different verse.** The digital copy had the end of Exodus 18:10 in 18:11. We follow the printings.
- **References in brackets are the editor's.** Seven Psalm verses have one, such as "[1 Kings 21.]", because the old Bibles print them there.
- **Notes and introductions were checked less closely.** The 1914 printing leaves out some of the notes and rewrites many book introductions with newer dates. We kept the digital copy's older versions, and only fixed words where both printings agree. They were part of the second comparison, but not of the random samples.
- **Twelve chapter summaries are missing.** The digital copy leaves out the editor's summaries of Job 2 to 10, Joel 2 and 3, and Jonas 4, which both printings have. No Scripture is missing there.
- **Verse numbers.** The digital copy numbers part of Proverbs 12:11 as a second 12:12, and starts again inside Psalms 9 and 113. The script puts these right. Psalm 115 starts at verse 10 and Psalm 147 at verse 12, as in the Vulgate.
- **Our notes are few.** They cover the editor's comments that we found to clash with the Second Vatican Council's teaching on Jews, Muslims, other Christians and other religions. More may exist.

## Places we kept

Here the 1914 printing differs, but the 1912 printing agrees with the digital copy or can't confirm the change. Words are in lower case, with a neighboring word on each side where there is one.

| Verse | Our text | 1914 printing | Page |
|---|---|---|---|
| Genesis 49:6 | their self will they | their selfwill they | 59 |
| Exodus 14:16 | thy hand over | thy hands over | 77 |
| Exodus 21:19 | the physicians | the physician | 84 |
| Exodus 35:11 | the bars the | the oars the | 101 |
| Numbers 32:33 | thereof round | thereof and round | 180 |
| Numbers 33:9 | of waters and | of water and | 180 |
| Numbers 34:10 | bounds towards the | bounds toward the | 182 |
| Josue 15:19 | thou hast given | thou has given | 240 |
| Josue 15:44 | and ceila and | and celia and | 240 |
| Josue 22:27 | victims and sacrifices | victims of sacrifices | 247 |
| 1 Kings 4:2 | there were slain | there was slain | 286 |
| 3 Kings 4:14 | ahinadab the | abinadab the | 355 |
| 4 Kings 8:16 | israel and of josaphat | israel josaphat | 395 |
| 4 Kings 8:16 | josaphat king | josaphat being king | 395 |
| 1 Paralipomenon 1:23 | all these | all of these | 419 |
| 1 Paralipomenon 6:73 | and anem with | and anen with | 426 |
| 1 Esdras 3:4 | the commandment the | the commandments the | 489 |
| 1 Esdras 3:5 | both on the | both of the | 489 |
| 1 Esdras 3:12 | the chief of | the chiefs of | 489 |
| 1 Esdras 4:3 | the chief of | the chiefs of | 489 |
| 1 Esdras 9:12 | have your children | have our children | 496 |
| Judith 1:9 | jerusalem and | jerusalem but another of the same name who reigned in ninive and | 524 |
| Psalm 11:2 | now no | now o no | 585 |
| Psalm 44:7 | a sceptre of | a scepter of | 603 |
| Psalm 61:5 | my price i | my pride i | 610 |
| Psalm 72:2 | had well nigh slipped | had wellnigh slipped | 617 |
| Psalm 79:9 | thou hast brought | thou has brought | 623 |
| Psalm 87:4 | life hath drawn | life has drawn | 626 |
| Psalm 106:17 | their injustices | their injustice | 638 |
| Psalm 126:5 | filled the desire | filled his desire | 649 |
| Proverbs 4:24 | a froward mouth | a forward mouth | 661 |
| Proverbs 5:2 | thou mayst keep | thou mayest keep | 661 |
| Proverbs 5:5 | into death and | into depth and | 661 |
| Proverbs 6:3 | the hand of | the hands of | 661 |
| Ezechiel 36:2 | said of you | said to you | 932 |
| Osee 8:11 | ephraim hath made | ephraim has made | 978 |
| Joel 2:25 | the years which | the ears which | 984 |
| Jonas 2:9 | that in vain | that are vain | 994 |
| Sophonias 1:11 | is hush all | is hushed all | 1008 |
| 1 Machabees 11:49 | their mind and | their minds and | 1051 |
| 2 Machabees 6:28 | men if with | men with | 1070 |
| 2 Machabees 14:8 | king's interests but | king's interest but | 1083 |
| 2 Machabees 14:27 | wrote to nicanor | wrote nicanor | 1083 |
| Matthew 1:25 | her first born son | her firstborn son | 4 |
| Matthew 2:16 | the menchildren that | the men children that | 4 |
| Matthew 3:4 | of camel's hair | of camels hair | 5 |
| Matthew 5:13 | nothing anymore but | nothing any more but | 7 |
| Matthew 5:23 | hath anything against | hath any thing against | 7 |
| Matthew 5:29 | than thy | than that thy | 8 |
| Matthew 8:30 | them a herd | them an herd | 11 |
| Matthew 13:8 | an hundred fold some | an hundredfold some | 17 |
| Matthew 13:47 | all kinds of | all kind of | 19 |
| Matthew 14:15 | now passed send | now past send | 20 |
| Matthew 14:18 | who said | he said | 20 |
| Matthew 14:19 | the multitude to | the multitudes to | 20 |
| Matthew 17:23 | the didrachma | the didrachmas | 24 |
| Matthew 18:19 | concerning anything whatsoever | concerning any thing whatsoever | 25 |
| Matthew 19:3 | him saying | him and saying | 26 |
| Matthew 20:3 | the marketplace idle | the market place idle | 27 |
| Matthew 20:7 | go ye also | go you also | 27 |
| Mark 8:6 | the people to | the multitude to | 51 |
| Mark 8:6 | down on the | down upon the | 51 |
| Mark 15:17 | they clothed him | they clothe him | 62 |
| Luke 2:7 | her first born son | her firstborn son | 67 |
| Luke 12:45 | and maid servants and | and maidservants and | 85 |
| Luke 20:8 | tell you by | tell thee by | 95 |
| John 6:17 | was not come | was come | 111 |
| Acts 24:19 | had anything against | had any thing against | 164 |
| Acts 28:19 | had anything to | had any thing to | 169 |
| Romans 9:33 | a stumbling stone and | a stumblingstone and | 180 |
| Romans 11:9 | a stumbling block and | a stumblingblock and | 181 |
| 1 Corinthians 2:2 | know anything among | know any thing among | 188 |
| 1 Corinthians 4:4 | of anything yet | of any thing yet | 189 |
| 1 Corinthians 14:35 | learn anything let | learn any thing let | 199 |
| Hebrews 2:16 | for nowhere doth | for no where doth | 248 |
