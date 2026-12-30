# Tests

Follow the project's own test layout, names and libraries. Where it has none,
use these defaults.

## What to test, and where

- Assert on what a user of the code sees: a return value, a response, rendered
  text, a stored row. A test that breaks when only the internals change is
  testing the wrong thing.
- Test at the lowest level where the bug could appear. Faults between correct
  parts need one test that runs the whole path, from input to visible output.
- If the bug lives at a real boundary, such as a socket, a terminal, a browser or
  the clipboard, use the real one. A test that goes around it proves nothing.
- Pin a physical property, such as "no allocation in this loop" or "one query
  per request", in a test of its own, and only if the design depends on it.

## How to write them

- Name the scenario: `given_empty_cart_when_item_added_then_total_is_its_price`,
  or the closest form the language allows. Keep one action per test.
- Group tests by the feature they cover, not by source file.
- Use plain assertions. Snapshot or property-testing libraries are a separate
  decision, not a default.
- Break the code on purpose, once, and watch the new test fail.

## Warning signs

- The test only checks that a call succeeded, not what it returned.
- Visibility was widened so that a test could reach an internal.
- The test mocks the thing it claims to test.
- A flaky test was retried until it passed. Find the ordering, timing or shared
  state behind it.
