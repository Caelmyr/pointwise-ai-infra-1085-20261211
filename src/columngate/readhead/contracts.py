"""Readout commands and immutable exposure references."""

from columngate.catalog.contracts import MAX_LEVEL, MAX_WIDTH
from columngate.values import Rejection, array, identifier, integer, object_fields


STEPS = {'native': 1, 'paired': 2}


def frame_input(data):
    data = object_fields(data, ('exposure', 'certificate', 'mode', 'charges'), ('material',))
    mode = data['mode']
    if not isinstance(mode, str) or mode not in STEPS:
        raise Rejection('readout mode must be native or paired')
    return {
        'exposure': identifier(data['exposure'], 'exposure'),
        'certificate': identifier(data['certificate'], 'certificate'),
        'mode': mode,
        'material': identifier(data.get('material', 'panel'), 'material'),
        'charges': [integer(sample, 'charge', -MAX_LEVEL, MAX_LEVEL)
                    for sample in array(data['charges'], 'charges', MAX_WIDTH)],
    }


def read_ref(data):
    return identifier(object_fields(data, ('exposure',))['exposure'], 'exposure')


def inventory_input(data):
    args = object_fields(data, ('camera',), ('revision', 'mode'))
    params = {'camera': identifier(args['camera'], 'camera')}
    if 'revision' in args:
        params['revision'] = identifier(args['revision'], 'revision')
    if 'mode' in args:
        mode = args['mode']
        if not isinstance(mode, str) or mode not in STEPS:
            raise Rejection('invalid mode filter')
        params['mode'] = mode
    return params
