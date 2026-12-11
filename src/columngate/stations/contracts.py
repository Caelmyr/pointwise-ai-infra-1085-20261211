"""The two physical receivers and their intake requests."""

from columngate.catalog.contracts import MAX_LEVEL, MAX_WIDTH
from columngate.footprint.contracts import KINDS
from columngate.values import Rejection, identifier, integer, object_fields


def station_input(data):
    values = object_fields(data, ('station', 'kind', 'threshold', 'min_width'), ('bench',))
    kind = values['kind']
    if kind not in KINDS:
        raise Rejection('invalid receiver type')
    width = integer(values['min_width'], 'min_width', 1, MAX_WIDTH)
    if kind == 'edge' and width != 2:
        raise Rejection('edge station compares exactly two native columns')
    return {
        'station': identifier(values['station'], 'station'), 'kind': kind,
        'threshold': integer(values['threshold'], 'threshold', 0, 2*MAX_LEVEL),
        'min_width': width, 'bench': identifier(values.get('bench', 'intake'), 'bench'),
    }


def claim(data):
    values = object_fields(data, ('slip', 'station', 'exposure', 'start', 'stop'))
    return {
        'slip': identifier(values['slip'], 'slip'),
        'station': identifier(values['station'], 'station'),
        'exposure': identifier(values['exposure'], 'exposure'),
        'start': integer(values['start'], 'start', 0, MAX_WIDTH-1),
        'stop': integer(values['stop'], 'stop', 1, MAX_WIDTH),
    }


def station_ref(data):
    return identifier(object_fields(data, ('station',))['station'], 'station')


def slip_ref(data):
    return identifier(object_fields(data, ('slip',))['slip'], 'slip')
