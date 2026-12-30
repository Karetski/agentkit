---
name: challenge-work
description: Try to break a change, design, plan, document or claim before others rely on it, and keep only the findings that evidence supports. Use for "challenge this", "tear this apart", "what could this break", "are we sure", "is this overkill", "what can we delete", when reviewing a risky or suspiciously small change, when a shared schema or protocol changed, or before merging a new subsystem. It reports findings and does not apply fixes.
---

# challenge-work

A review that sounds right is worth nothing until something proves it. Find the
few facts that the work depends on, and try to make each of them false.

If you produced the work in this session, give the review to a fresh subagent
where one is available, because you will repeat your own reasoning. Pass it the
scope, the intent, and this skill. Leave out your conclusions.

## Steps

1. **State the intent** in one or two sentences, from the request, the commits or
   the document itself. A finding counts only if it breaks this intent. If the
   project has written principles, read them now: a broken one also counts.
2. **Name what it rests on.** Most risky-looking work is safe because of one or two
   facts, such as "this only removes entries that have expired" or "the
   supplier can deliver by March". Spend the time there, not on a long list.
3. **Look where a search stops.** For code: the source of the library being
   called, what runs later or concurrently, stored data in the old format, other
   languages that read the same bytes, upgrades. For a plan: dependencies on
   other people, the step nobody owns, what happens if it is late. For a
   document: the claim with no source, the reader it does not serve.
4. **Prove each finding** as far down this list as is cheap:
   1. asserted;
   2. pointed at in a line or a source;
   3. traced step by step;
   4. shown by a command, a test or a calculation;
   5. reproduced in the real thing.

   Drop anything still at 1. For code, aim for 4.
5. **Merge** findings that share a cause, and rank them by harm times likelihood.

Do not report style, naming, or trouble that needs some future change to matter.
"No findings" is a good result.

## Special reviews

- Something exists in two places that must agree, such as a schema, a wire
  format, generated code or a shared constant: read `references/contracts.md`.
- The question is whether something should exist at all, or what can be removed:
  read `references/deletion.md`.
- The claim is a speed or a cost: measure it, and use the measure-performance
  skill if it is available.

## Output

- **Verdict:** ship, revise or reject, in one line.
- **What it rests on:** each fact, with how far it was proven. Write "unproven" if it was not.
- **Findings:** for each, how it fails, the evidence (command and output, or
  source), and the harm.
- **Checked and cleared:** what looked risky and is not, with the reason.
