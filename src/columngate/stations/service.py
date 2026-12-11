"""Intake actual readouts and issue durable receiver slips."""

from columngate.footprint import service as footprint
from columngate.readhead import service as readhead
from columngate.values import Rejection, exact_replay, identifier, object_fields, seal, select

from .contracts import claim, slip_ref, station_input, station_ref
from .receipts import REQUEST, issue, tally, unchanged


def load(book, key):
    receiver = book['receivers'].get(key)
    if receiver is None:
        raise Rejection(f'receiver {key} does not exist', 404)
    return receiver


def register(book, data):
    station = station_input(data)
    key = station['station']
    station['digest'] = seal(station)
    old = book['receivers'].get(key)
    if old is not None:
        exact_replay('receiver', old, station)
        return old
    book['receivers'][key] = station
    return station


def inspect(book, data):
    return load(book, station_ref(data))


def receive(book, data):
    request = claim(data)
    code = request['slip']
    existing = book['slips'].get(code)
    if existing is not None:
        exact_replay('receiver slip', select(existing, REQUEST), request)
        return existing
    receiver, review = review_request(book, request)
    if not review['eligible']:
        raise Rejection(f"intake refused: {review['reason']}", 409)
    result = issue(request, receiver, review)
    book['slips'][code] = result
    return result



def review_request(book, request):
    receiver = load(book, request['station'])
    if request['stop'] - request['start'] < receiver['min_width']:
        raise Rejection('request is narrower than the receiver minimum', 409)
    window = {**select(request, ('exposure', 'start', 'stop')), **select(receiver, ('kind', 'threshold'))}
    return receiver, footprint.prepare(book, window)


def station_preview(book, data):
    request = claim(data)
    receiver, result = review_request(book, request)
    stored = book['slips'].get(request['slip'])
    if stored is None:
        mode = 'available'
    elif select(stored, REQUEST) == request:
        mode = 'already_issued'
    else:
        mode = 'conflict'
    return {
        'station': receiver['station'], 'slip': request['slip'], 'readout_mode': result['readout_mode'],
        'measurement': result, 'identifier_state': mode,
        'may_issue': result['eligible'] and mode == 'available',
    }


def slip(book, data):
    code = slip_ref(data)
    entry = book['slips'].get(code)
    if entry is None:
        raise Rejection(f'no slip {code}', 404)
    return entry


def ledger(book, data):
    receiver = inspect(book, data)
    code = receiver['station']
    slips = [record for _, record in sorted(book['slips'].items()) if record['station'] == code]
    return {'station': code, 'issued': slips, **tally(slips)}


def verify(book, data):
    receipt = slip(book, data)
    receiver = load(book, receipt['station'])
    snapshot = readhead.load(book, receipt['exposure'])
    healthy = unchanged(receipt)
    same_receiver = receiver['digest'] == receipt['receiver_digest']
    readout_state = readhead.verify(book, {'exposure': snapshot['exposure']})
    same_source = snapshot['digest'] == receipt['source_digest'] and readout_state['digest_valid']
    cells = {item['start']: item for item in snapshot['cells']}
    matched_cells = [item['start'] for item in receipt['cells'] if cells.get(item['start']) == item]
    attached = len(matched_cells) == len(receipt['cells'])
    return {
        'slip': receipt['slip'], 'seal': healthy, 'receiver': same_receiver, 'exposure': same_source,
        'read_group_identity': attached, 'attached_groups': matched_cells,
        'topology': readout_state['valid'],
        'verified': healthy and same_receiver and same_source and attached and readout_state['valid'],
    }


def exposure_receipts(book, data):
    identifier_value = identifier(object_fields(data, ('exposure',))['exposure'], 'exposure')
    exposure = readhead.load(book, identifier_value)
    slips = [record for _, record in sorted(book['slips'].items())
             if record['exposure'] == identifier_value]
    return {'exposure': identifier_value, 'readout_mode': exposure['mode'],
            'receipts': slips, 'receivers': sorted({item['station'] for item in slips})}


def verify_intake(book, data):
    receiver = inspect(book, data)
    code = receiver['station']
    results = []
    for key, record in sorted(book['slips'].items()):
        if record['station'] == code:
            results.append(verify(book, {'slip': key}))
    return {'station': code, 'passed': sorted(item['slip'] for item in results if item['verified']),
            'failed': [item for item in results if not item['verified']]}


def verify_receiver_geometry(book, data):
    station = inspect(book, data)
    widths = []
    for record in book['slips'].values():
        if record['station'] != station['station']:
            continue
        actual = record['stop'] - record['start']
        if actual < station['min_width'] or record['kind'] != station['kind']:
            widths.append({'slip': record['slip'], 'declared_width': actual, 'kind': record['kind']})
    return {'station': station['station'], 'min_width': station['min_width'], 'incompatible_slips': widths}
