# Special cases

Each section applies only if the code has what its heading describes. If it does
not, skip the section. Do not build the structure in order to follow the advice.

## Plugins or extensions

- Extensions declare what they contribute (commands, settings, views) in a
  manifest that the host can read without running their code. The host loads the
  code when a contribution is first used. *Source: VS Code contribution points.*
- They talk to the host through a small versioned protocol with optional
  capabilities. A missing capability turns off one feature, not the extension.
  *Source: Language Server Protocol.*
- Built-in features use the same interface. A private shortcut means that the
  public interface is not good enough.

## Many kinds of addressable resources

- Give them one address format, checked in one place, and one way to resolve an
  address. A new kind gets a new prefix, not a new lookup function.
  *Source: Pike et al., "The Use of Name Spaces in Plan 9".*

## Components that react to each other

- If several unrelated parts react to a change, publish one named event and let
  them subscribe. If exactly one part reacts, call it directly: an event would
  only hide the connection. *Source: Alan Kay on messaging.*
- Bound how deeply events may trigger events, and test the bound.

## A hot loop over much data

- Choose the memory layout before the algorithm. Contiguous arrays and enums
  suit large scans better than pointers to separately allocated objects.
  *Source: Mike Acton, "Data-Oriented Design and C++".*
- Off the hot path, prefer whatever reads best.

## Long-running parts that must survive each other

- Isolate each part, and give it a supervisor with a restart limit. When the
  limit is reached, the failure goes up as a visible event, not into a log line.
  *Source: Joe Armstrong's thesis on Erlang.*
- Use one structured logging pipeline with request or job ids. Keep it quiet
  inside hot loops, and measure after adding to them.
