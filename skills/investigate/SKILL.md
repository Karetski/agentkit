---
name: investigate
description: Answer a question from evidence and explain it so that the reader understands. Use for "how does this work", "why is it like this", "what happened", "is this true", for comparing products, libraries or approaches, for researching a topic across sources, for analyzing data, or for getting to know an unfamiliar codebase or subject. The result is an answer, not a change.
---

# investigate

The reader sees only your answer, not your research. They need to know what is
true, how sure you are, and where to check.

## Steps

1. **Pin the question.** Say what decision or understanding the answer serves. If it
   can be read in two ways, answer the likelier one and say so.
2. **Go to the source that can settle it:**
   - *how something works*: the code, configuration or product itself, run if possible;
   - *why it is this way*: the record, meaning commits, reviews, decision notes and
     issues. Code shows what was done, never why;
   - *what is true in the world*: the primary source, such as the specification,
     the paper, the vendor's own page or the raw data. Note its date;
   - *what the numbers say*: the raw rows. Before counting, check for duplicates,
     missing values, mixed units and what one row stands for.
3. **Look for what would prove you wrong.** Search for the opposite claim. Two
   articles that repeat one press release are one source.
4. **Settle conflicts** by running, measuring or finding a more direct source.
   When documentation and behavior disagree, the behavior is what happens. Report
   the disagreement.
5. **Stop** when more reading no longer changes the answer.

## Say how you know

- Link or cite each claim that matters, next to the claim. Open every link you give.
- Mark what you inferred. Write "the commit does not say why; probably..." and
  never a reason presented as the author's.
- Say what the sources do not answer. Finding nothing in one search does not show
  that nothing exists.

## Explain it

- Give the answer first, in a sentence or two. Then the reasoning, as deep as the
  reader's purpose needs.
- Build from what the reader knows. Define a term when it first appears.
- Follow one concrete case from start to end instead of listing the parts.
- Use a diagram or table when there are three or more interacting parts. For
  something complicated, add one part at a time.

For a comparison, choose the criteria from the reader's situation before scoring,
show the few that separate the options, and recommend one. Say what would change
the recommendation.
