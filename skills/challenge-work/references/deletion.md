# What can be removed

The output is a ranked list of removals. Suggest no additions, renames or
comments. Applies equally to code, documents, processes and settings.

Test each part by asking what concrete trouble would follow if it were gone. If
nobody can name any, list it. Likely candidates:

- an abstraction with one implementation or one caller, unless it is a real test
  or system boundary;
- a wrapper that forwards almost everything;
- a setting, flag or parameter that only ever has one value;
- a generalization for a case that has not arrived;
- an optimization without a measurement;
- a second way to do something that already has one;
- text that restates the code, another document, or what every reader knows;
- unreachable code, finished migrations, and work whose result nobody uses.

Keep, and say so:

- assertions and guards, unless you can show the invariant is enforced elsewhere;
- anything a search calls unused but that is reached by name, by configuration or
  from outside the repository. Check those routes first.

For each removal, give the location, what goes, why it is safe, and roughly how
many lines or steps it saves. Rank by that saving. List what you considered and
kept separately. Five certain removals are better than fifty guesses.

If the thing is currently broken, stop and say so. Fix it first, then simplify.
