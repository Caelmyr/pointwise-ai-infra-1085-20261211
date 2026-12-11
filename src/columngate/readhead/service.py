"""Commit one physical readout for an exposure and preserve its provenance."""

from columngate.catalog import service as catalog
from columngate.footprint.mode import decide, require
from columngate.pattern import service as pattern
from columngate.values import (Rejection, exact_replay, identifier, integer, object_fields,
                                seal, select)

from .contracts import STEPS, auto_input, frame_input, inventory_input, read_ref, review_input
from .sensor import check_topology, integrate, trace


HEADER = ('exposure', 'certificate', 'mode', 'material')


def selection_view(selection):
    return select(selection, ('mode', 'reason', 'bands'))


def review(book, data):
    """Show the one mode an automatic request would lock, without consuming it."""
    request = review_input(data)
    proof = pattern.load(book, request['certificate'])
    card = catalog.for_certificate(book, proof)
    selection = decide(card, proof, request['kind'], request['start'], request['stop'])
    return {
        'exposure': request['exposure'], 'certificate': request['certificate'],
        'kind': request['kind'], 'start': request['start'], 'stop': request['stop'],
        'bands': selection['bands'], 'selected_mode': selection['mode'],
        'reason': selection['reason'],
        'state': 'available' if selection['mode'] is not None else 'refused',
        'may_capture': selection['mode'] is not None,
    }


def find_request(book, request_digest):
    for exposure in book['exposures'].values():
        if exposure.get('request_digest') == request_digest:
            return exposure
    return None


def capture(book, data):
    wanted = object_fields(data, ('exposure', 'certificate', 'charges'),
                           ('material', 'mode', 'kind', 'start', 'stop'))
    if 'mode' in wanted:
        if set(wanted) & {'kind', 'start', 'stop'}:
            raise Rejection('a manual readout may not carry a receiver window')
        return _manual_capture(book, frame_input(wanted))
    return _auto_capture(book, auto_input(wanted))


def _manual_capture(book, input_frame):
    key = input_frame['exposure']
    identity = seal(input_frame)
    previous = book['exposures'].get(key)
    if previous is not None:
        exact_replay('consumed exposure', previous['input_digest'], identity)
        return summary(previous)
    proof = pattern.load(book, input_frame['certificate'])
    card = catalog.for_certificate(book, proof)
    if len(input_frame['charges']) != card['width']:
        raise Rejection('charge register width does not match the sensor')
    record = _store(book, input_frame, proof, card, input_frame['mode'],
                    request_digest=identity)
    return summary(record)


def _auto_capture(book, input_frame):
    key = input_frame['exposure']
    identity = seal(input_frame)
    replay = find_request(book, identity)
    if replay is not None:
        if replay['exposure'] != key:
            raise Rejection('automatic readout was already committed under another exposure', 409)
        return summary(replay)
    if key in book['exposures']:
        raise Rejection('exposure was already consumed before automatic selection', 409)
    proof = pattern.load(book, input_frame['certificate'])
    card = catalog.for_certificate(book, proof)
    if len(input_frame['charges']) != card['width']:
        raise Rejection('charge register width does not match the sensor')
    selection = require(card, proof, input_frame['kind'], input_frame['start'], input_frame['stop'])
    record = _store(book, input_frame, proof, card, selection['mode'],
                    request_digest=identity, selection=selection_view(selection))
    return summary(record)


def _store(book, input_frame, proof, card, mode, request_digest, selection=None):
    key = input_frame['exposure']
    record = {
        **select(input_frame, ('exposure', 'certificate', 'material')),
        'mode': mode, 'input_digest': seal({**input_frame, 'mode': mode}),
        'request_digest': request_digest,
        'certificate_digest': proof['digest'], 'camera': card['camera'], 'revision': card['revision'],
        'width': card['width'], 'cells': integrate(input_frame['charges'], mode),
    }
    if selection is not None:
        record['selection'] = selection
    record['digest'] = seal(record)
    book['exposures'][key] = record
    return record


def load(book, key):
    exposure = book['exposures'].get(key)
    if exposure is None:
        raise Rejection(f'exposure {key} unavailable', 404)
    return exposure


def summary(exposure):
    fields = (*HEADER, 'camera', 'revision', 'width', 'digest', 'selection')
    return {
        **{key: exposure[key] for key in fields if key in exposure},
        **trace(exposure['cells']),
    }


def show(book, data):
    return load(book, read_ref(data))


def inventory(book, data):
    filters = inventory_input(data)
    records = []
    for key in sorted(book['exposures']):
        shot = book['exposures'][key]
        if all(shot[field] == requested for field, requested in filters.items()):
            records.append(summary(shot))
    return {'filters': filters, 'exposures': records}


def verify(book, data):
    shot = show(book, data)
    only_payload = {key: value for key, value in shot.items() if key != 'digest'}
    result = check_topology(shot)
    return {'exposure': shot['exposure'], 'digest_valid': seal(only_payload) == shot['digest'], **result}


def readout_segment(book, data):
    values = object_fields(data, ('exposure', 'first', 'count'))
    shot = load(book, read_ref(select(values, ('exposure',))))
    groups = shot['cells']
    first = integer(values['first'], 'first', 0, len(groups))
    budget = integer(values['count'], 'count', 1, shot['width'])
    found = groups[first:first+budget]
    position = first+len(found)
    return {
        'exposure': shot['exposure'], 'readout_mode': shot['mode'], 'first_group': first,
        'next_group': position if position < len(groups) else None, 'groups': found,
        'source_digest': shot['digest'], **trace(found),
    }


def by_material(book, data):
    material = identifier(object_fields(data, ('material',))['material'], 'material')
    shots = []
    for _, exposure in sorted(book['exposures'].items()):
        if exposure['material'] == material:
            shots.append(summary(exposure))
    return {'material': material, 'seen': len(shots), 'exposures': shots}


def electrical_report(book, data):
    shot = show(book, data)
    cells = shot['cells']
    levels = {'negative': [], 'positive': [], 'zero': []}
    for cell in cells:
        level = cell['sum']
        group = 'negative' if level < 0 else 'positive' if level > 0 else 'zero'
        levels[group].append([cell['start'], cell['stop']])
    return {'exposure': shot['exposure'], 'charged_intervals': levels,
            'readout_mode': shot['mode'], 'integrity': verify(book, data), **trace(cells)}


def readout_capacity(book, data):
    """Report the physical readhead geometry before a shutter is consumed."""
    form = object_fields(data, ('exposure', 'certificate'))
    exposure = identifier(form['exposure'], 'exposure')
    cert = identifier(form['certificate'], 'certificate')
    proof = pattern.load(book, cert)
    fixture = catalog.for_certificate(book, proof)
    existing = book['exposures'].get(exposure)
    available = []
    if existing is None:
        for mode, step in STEPS.items():
            available.append({'mode': mode, 'groups': fixture['width']//step, 'columns_per_group': step})
    return {
        'exposure': exposure, 'certificate': cert, 'camera': fixture['camera'], 'revision': fixture['revision'],
        'sensor_width': fixture['width'], 'available': available,
        'consumed': existing is not None,
        'loaded_mode': existing['mode'] if existing is not None else None,
        'readout_certificate': existing['certificate'] if existing is not None else None,
    }
