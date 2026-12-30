---
name: design-code
description: Settle the shape of code before writing it - the caller's view, the data, the boundaries, and how it fails. Use when adding or reshaping a module, type, API, schema, event, config key or extension point, when asked "how should we structure this" or "where should this live", when refactoring across functions, or when deciding what to test and at which level. Skip it for a change inside one function whose shape is already clear.
---

# design-code

Decide the shape first, because the logic follows from it. The questions below
are lenses, not laws: use the ones the design raises, and take the simplest
shape that answers them.

## Steps

1. **Read what exists.** Find the nearest similar thing in the codebase, its
   callers, and any written principles the project has. Those outrank this skill.
2. **Write the caller's code first.** Two or three real call sites, as you wish
   they read. An awkward call site is a design fault.
3. **Name the data.** Write the core types or tables and who owns each piece of
   state, before any function body.
4. **Ask the questions** that apply.
5. **Compare.** If the choice is expensive to reverse, sketch a second shape that
   differs in kind, not in detail. If running something would decide it, build a
   throwaway version.

## Questions

| Question | Prefer | A sign it is wrong |
|---|---|---|
| Does each part do one job? | Data, identity, lifetime and behavior kept apart | A "manager" that stores, mutates, observes and dispatches |
| Is this a new kind of thing, or a variant of one we have? | A variant of the existing structure | A second registry, renderer or pipeline beside the first |
| Can the parts be combined, and the combination named? | A small part, a way to combine parts, a name for the result | Every caller rebuilds the same combination |
| Can a wrong state be written down? | One type, table or state machine that rules it out | Several booleans, or the same condition repeated across files |
| Where is outside data checked? | Once, where it enters; trusted after that | Defensive checks deep inside |
| Which copy is the truth? | One source, with every other copy derived and checked | Two lists kept in step by hand |
| What if it stops halfway, or runs twice? | The same end state either way | A cleanup step that must not be skipped |
| Who else writes this? | Separate state for each writer | A lock around something that need not be shared |
| Who handles a failure? | The layer that can act on it | A handler that logs and continues |
| How does the old way end? | Move every caller and delete it in the same change | A compatibility layer with no end date |

When one fault breaks several answers, report it once. When two answers
conflict, name the tradeoff and pick one.

Read `references/special-cases.md` if the code has a plugin interface, many kinds
of addressable resources, components that react to each other's events, a hot
loop over much data, or long-running parts that must survive each other's
failures. Read `references/tests.md` when planning or writing tests.

## Inside a function

- Handle the exceptional cases first, then normalize, compute, and return.
- About ten independent branches is the point to look for a table, a type or a
  second function. Parsers, dispatchers and layout code may exceed it.
- A boolean parameter that selects between two behaviors is two functions.
- Code that detects a problem returns facts. It does not also format, log or repair.
- Abort on a broken internal invariant. Return an absent value or a typed error
  for a failure that callers should expect.
- A helper with one caller needs a reason: a name that explains, or a real test boundary.

## Output

For a proposal: the call sites, the core types, the boundaries, what gets
deleted, and the alternative you rejected with the reason. Point out every name
or format that others will depend on.
