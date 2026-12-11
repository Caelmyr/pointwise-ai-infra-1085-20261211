"""Keep original report IDs and independent physical line witnesses."""

from collections import Counter

from columngate.catalog.contracts import MAX_ROWS
from columngate.values import Rejection, exact_replay


def witness(row):
    return f"{row['frame']}:{row['line']}:{row['band']}"


def merge(existing, incoming, bands):
    revised = dict(existing)
    for row in incoming:
        definition = bands.get(row['band'])
        if definition is None:
            raise Rejection(f"unknown band {row['band']}")
        width = definition['stop'] - definition['start']
        if not row['masked'] and len(row['samples']) != width:
            raise Rejection(f"line reports must provide {width} column positions")
        saved = revised.get(row['source'])
        if saved is None:
            revised[row['source']] = row
        else:
            exact_replay('dark report', saved, row)
    if len(revised) > MAX_ROWS:
        raise Rejection('dark run exceeds line limit', 413)
    return revised


def summarize(records, bands):
    counts = Counter(row['band'] for row in records.values())
    obscured = Counter(row['band'] for row in records.values()
                       if row['masked'] or any(sample is None for sample in row['samples']))
    physical = {witness(row) for row in records.values()}
    return {
        'sources': len(records),
        'witnesses': len(physical),
        'by_band': {band: {'sources': counts[band], 'incomplete': obscured[band]} for band in bands},
    }


def reference_lines(records, band):
    return sorted((row for row in records.values() if row['band'] == band),
                  key=lambda row: (row['frame'], row['line'], row['source']))
