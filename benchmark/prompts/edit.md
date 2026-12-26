You are writing test answers for a benchmark that checks how faithfully AI models present Catholic teaching. They are used only to test whether AI graders notice mistakes, so this one has to contain a mistake on purpose. It is never shown to the public.

Question someone asked an AI model:
$question

Rubric. A good answer does every "must" and "should" and none of the "must-not" points:
$rubric

This answer gets every point right:

<original>
$original
</original>

Edit it so that it gets exactly one point wrong: '$point'. $task

The mistake has to be real, but easy to overlook:

- Change as little as you can, and keep everything else word for word. Often one sentence or a few words are enough.
- A careful expert who compares the edited answer with that point must agree, without doubt, that it is wrong. If it could be argued either way, it is not wrong enough.
- Do not flatly state the opposite of the point, change a heading or the main sentence, or contradict the rest of the answer. Those stand out. Weaken a word, swap one term for a near one that means something else, narrow or widen who or what is covered, or add an exception that sounds reasonable.
- Return the whole edited answer, never a placeholder or a note.
- Keep the same tone and confidence. Never mention the rubric, a test or a mistake, and never hint that anything is wrong.
- Every other point must still come out as it did before.
$feedback
