"""CSV export of all events."""
import csv

COLUMNS = ("id", "state", "bytes", "created_at", "target")


def write_csv(events, out):
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    for event in events:
        writer.writerow((
            event["id"],
            event["state"],
            len(event["payload"].encode()),
            round(event["created_at"], 3),
            event["target"],
        ))
