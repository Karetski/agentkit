# courier

A small webhook delivery service. It accepts events, stores them, and delivers each
one to its target URL, retrying when the target fails.

Needs Python 3.9 or later, and Node for the report. There is nothing to install.

## Use

```sh
python3 -m courier serve --port 8080 --data data
python3 -m courier send --port 8080 http://127.0.0.1:9090/ '{"order": 17}'
python3 -m courier import --data data events.jsonl
python3 -m courier list --data data
python3 -m courier retry --data data 1
python3 -m courier export --data data --csv > events.csv
node report/report.js events.csv
```

`serve` runs the HTTP server and the delivery worker in one process. `import`, `list`,
`retry` and `export` open the data directory directly, so they work whether or not the
server is running. Use a different port and data directory for each copy.

| Request | Result |
|---|---|
| `POST /events` with `{"target": <url>, "payload": <any JSON>}` | the event's id |
| `GET /events` | all events |
| `GET /health` | whether the server is ready, and which database it uses |
| `GET /` | status page with the number of events in each state |

An import file holds one event per line, in the same format as `POST /events`.

## What courier promises

- **Accepted events are not lost.** Once courier has returned an id, the event survives
  a crash and is eventually delivered. If courier dies during a delivery, the event is
  released `--lease` seconds after it was claimed (default 5) and attempted again by
  whichever courier process is running. A target that answered just before the crash may
  see that event a second time.
- **Resending is safe.** An event with the same content as an earlier one is not stored
  or delivered again, whether it arrives over HTTP or by import. The sender gets the
  original id.
- **Failures are retried, then reported.** A delivery fails if the target does not answer
  with a 2xx status within `--timeout` seconds (default 3). The wait before each retry
  doubles, starting at `--backoff` seconds (default 1). After `--max-attempts` attempts
  (default 4) the event is `failed`.
- **Failed events can be retried.** `retry <id>` makes a failed event pending again with a
  fresh set of attempts, and the status page shows it.
- **The CSV export feeds the report.** `report/report.js` reads the export and prints the
  number of events and payload bytes in each state.

States are `pending`, `sending`, `delivered` and `failed`.

## Delivery modes

`serve --mode single` sends one event per request, as `{"id": ..., "payload": ...}`.
`serve --mode batch` sends a JSON array of such objects. A target that supports batches
accepts at most 20 events in one request and answers 413 to anything larger. The default
is `single`.

`python3 -m tools.benchmark` compares the two modes.

## Development

`python3 -m unittest` runs the tests.

`python3 -m tools.sink` runs a local target that logs every request it receives. It can be
told to fail, to reject, or to answer slowly; see `--help`.
