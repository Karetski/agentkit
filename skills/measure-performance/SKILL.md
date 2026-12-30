---
name: measure-performance
description: Get a performance number that can be trusted, and find what limits it. Use when something is slow, when running a benchmark, when claiming or checking a speedup or regression, when choosing between options on speed or cost, or when changing code that runs per request, per frame, per tick or in an inner loop. Also use before reporting any measured result, including an eval score.
---

# measure-performance

Most wrong performance claims come from measuring something other than the work.
Reading code suggests where to look. Only a run shows what is slow.

## Before measuring

1. Write the claim you expect to make, in the words you would publish: "export is
   30% faster at the median on the 60,000-row file". The measurement tests that sentence.
2. State the budget or target, such as 16 ms per frame or 100 ms at the 99th
   percentile. Without one, say what a user would notice.
3. Read the script. Note what it times, what it ignores, and whether it counts errors.
4. Check what else is running on the machine.

## Questions a number must survive

1. **Did the work happen?** Confirm that requests arrived, rows were written and
   results were used. Lazy code and timeouts are very fast.
2. **Did it fail?** Count errors and check the output. Rejections are often quicker
   than successes.
3. **What limits it?** Name it: one core, the disk, a lock, the network, a
   setting, the load generator. If a change made no difference, the limit explains why.
4. **Was each side set up fairly?** Same data, versions, build type and cache
   state, and each tuned the way it would really run.
5. **Is it possible?** Removing a step that takes 10% of the time saves at most
   10%. A larger gain measured something else.
6. **Does it repeat?** Run each side at least five times, alternating. Report the
   median and the range. A gap within the range is no measurable difference.
7. **Does it matter?** Put it beside the whole operation that a user waits for.

For a rough figure, one run is enough if you answer 1 and 2 and say it was one run.

## Finding the fix

Profile first. Then try these in order, and stop when the target is met: do not do
the work; do not repeat it; do it less often; do it later or in the background; do
it concurrently, with a limit; do it more cheaply.

On a path that runs per request, frame or tick, look for:

- waiting on disk, network or a lock, and above all one wait per item in a loop;
- work that grows with all the data instead of the part that is needed;
- a queue, fan-out or cache with no limit;
- results rebuilt every time that could be kept until their input changes;
- large or repeated allocation. In languages without garbage collection, any
  allocation in the inner loop; elsewhere, only what is heavy enough to cause pauses.

A static read of such a path gives suspects, not verdicts. Mark them as
unmeasured. When a limit matters, pin it with a test on something stable, such as
the number of queries or allocations, and not on elapsed time.

## Output

Lead with the verdict: faster, slower, no measurable difference, or
inconclusive. Give the number, unit, number of runs, range and limiting factor:
"median 41 ms to 33 ms over 7 runs each, range 32 to 35 ms after, limited by JSON
parsing on one core". Call it inconclusive if question 1, 2 or 4 is open.
