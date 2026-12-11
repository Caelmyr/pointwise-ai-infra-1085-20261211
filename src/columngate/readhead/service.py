"""Commit one physical readout for an exposure and preserve its provenance."""

from columngate.catalog import service as catalog
from columngate.pattern import service as pattern
from columngate.values import Rejection, exact_replay, identifier, integer, object_fields, seal, select

from .contracts import frame_input, inventory_input, read_ref
from .sensor import check_topology, integrate, trace


HEADER = ('exposure', 'certificate', 'mode', 'material')


def capture(book, data):
    input_frame = frame_input(data)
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
    record = {
        **select(input_frame, HEADER), 'input_digest': identity,
        'certificate_digest': proof['digest'], 'camera': card['camera'], 'revision': card['revision'],
        'width': card['width'], 'cells': integrate(input_frame['charges'], input_frame['mode']),
    }
    record['digest'] = seal(record)
    book['exposures'][key] = record
    return summary(record)


def load(book, key):
    exposure = book['exposures'].get(key)
    if exposure is None:
        raise Rejection(f'exposure {key} unavailable', 404)
    return exposure


def summary(exposure):
    return {
        **select(exposure, (*HEADER, 'camera', 'revision', 'width', 'digest')),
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
    from .contracts import STEPS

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
