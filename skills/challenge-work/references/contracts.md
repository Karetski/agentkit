# Things that must agree

For a schema, wire format, generated file, fixture or constant that lives in
more than one place. The two sides can both build and pass their tests while
disagreeing.

Start by naming the one source that is authoritative and listing every copy
derived from it, including documentation. Then check:

1. **Generated copies.** Run the generator in its check mode, or run it and look
   at the diff. Name the command.
2. **Fixtures.** Recorded payloads were regenerated for each changed message, and
   the diff shows only the intended change.
3. **Round trip.** Each new or changed field is encoded and decoded by a test
   that compares the values. A test that the type is registered is not enough.
4. **Both ends.** A real producer and a real consumer exist. A default branch or
   a stub does not count.
5. **Old data.** Payloads written before the change can still be read, and old
   readers survive new payloads for as long as both run.
6. **Identity on the wire.**
   - Formats with numbered fields (Protocol Buffers, Thrift): order does not
     matter. No number may change or be reused, including those of deleted fields.
   - Positional formats (bincode, enums stored by declaration order): position is
     the identity. Do not reorder or insert. A new enum value at the end is
     usually safe, but a new field at the end can still make old data unreadable.
7. **Constants.** Every copy of a changed value moved.

Checks 1, 2 and 7 are mechanical. If CI does not run them, report that as a
finding of its own.
