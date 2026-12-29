#!/usr/bin/env node
// Prints the number of events and payload bytes per state.
// Usage: node report/report.js <export.csv>
const fs = require("node:fs");

const STATE = 1;
const BYTES = 2;

const totals = new Map();
const lines = fs.readFileSync(process.argv[2], "utf8").trim().split("\n");
for (const line of lines.slice(1)) {
  const fields = line.split(",");
  const total = totals.get(fields[STATE]) ?? { events: 0, bytes: 0 };
  total.events += 1;
  total.bytes += Number(fields[BYTES]);
  totals.set(fields[STATE], total);
}
for (const [state, { events, bytes }] of [...totals].sort()) {
  console.log(`${state}: ${events} events, ${bytes} bytes`);
}
