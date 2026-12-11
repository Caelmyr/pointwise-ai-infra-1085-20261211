"""Capture, account for, and freeze the camera's dark evidence."""

from columngate.catalog import service as catalog
from columngate.values import Rejection, exact_replay, seal, select

from .contracts import exposure_setup, line_ref, run_ref, upload
from .lines import merge, reference_lines, summarize


KEYS = ('run', 'camera', 'revision', 'shutter')


def load(book, key):
    run = book['dark_runs'].get(key)
    if run is None:
        raise Rejection(f'dark run {key} not found', 404)
    return run


def overview(run):
    return {**select(run, (*KEYS, 'locked', 'digest')), **summarize(run['lines'], run['bands'])}


def open_run(book, data):
    request = exposure_setup(data)
    key = request['run']
    current = book['dark_runs'].get(key)
    if current is not None:
        exact_replay('dark run', select(current, KEYS), request)
        return overview(current)
    card = catalog.load(book, request['camera'], request['revision'])
    entry = {
        **request, 'fixture_digest': card['digest'], 'locked': False,
        'bands': [band['band'] for band in card['bands']], 'lines': {}, 'digest': None,
    }
    book['dark_runs'][key] = entry
    return overview(entry)


def add(book, data):
    key, incoming = upload(data)
    run = load(book, key)
    card = catalog.for_certificate(book, run)
    revised = merge(run['lines'], incoming, catalog.bands(card))
    if run['locked']:
        exact_replay('locked dark run', run['lines'], revised)
    else:
        run['lines'] = revised
    return overview(run)


def freeze(book, data):
    run = load(book, run_ref(data))
    if not run['locked']:
        if not run['lines']:
            raise Rejection('cannot close a dark run without reports', 409)
        run['digest'] = seal(select(run, (*KEYS, 'fixture_digest', 'lines')))
        run['locked'] = True
    return overview(run)


def status(book, data):
    return overview(load(book, run_ref(data)))


def trace(book, data):
    key, frame, line = line_ref(data)
    run = load(book, key)
    records = [row for _, row in sorted(run['lines'].items())
               if row['frame'] == frame and row['line'] == line]
    if not records:
        raise Rejection('physical line is not in the dark run', 404)
    return {'run': key, 'frame': frame, 'line': line, 'reports': records}


def evidence(book, key, band):
    return reference_lines(load(book, key)['lines'], band)


def verify(book, data):
    run = load(book, run_ref(data))
    if not run['locked']:
        raise Rejection('no evidence digest before the run closes', 409)
    document = select(run, (*KEYS, 'fixture_digest', 'lines'))
    actual = seal(document)
    card = catalog.load(book, run['camera'], run['revision'])
    return {
        'run': run['run'], 'retained_digest': run['digest'], 'actual_digest': actual,
        'report_integrity': actual == run['digest'],
        'fixture_integrity': card['digest'] == run['fixture_digest'],
    }


def worklist(book, data):
    run = load(book, run_ref(data))
    card = catalog.for_certificate(book, run)
    grouped = {band['band']: {} for band in card['bands']}
    for row in run['lines'].values():
        key = (row['frame'], row['line'])
        signatures = grouped[row['band']].setdefault(key, set())
        if not row['masked'] and None not in row['samples']:
            signatures.add(tuple(row['samples']))
    stations = []
    for band in card['bands']:
        witnesses = grouped[band['band']]
        complete = 0
        pending = []
        conflicting = []
        for (frame, line), signatures in sorted(witnesses.items()):
            witness = {'frame': frame, 'line': line}
            if len(signatures) == 1:
                complete += 1
            elif signatures:
                conflicting.append(witness)
            else:
                pending.append(witness)
        stations.append({
            'band': band['band'], 'complete_lines': complete,
            'missing_at_least': max(0, band['min_rows'] - complete),
            'pending': pending, 'conflicting': conflicting,
        })
    return {'run': run['run'], 'locked': run['locked'], 'bands': stations}
