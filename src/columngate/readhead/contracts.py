"""Readout commands and immutable exposure references."""

from columngate.catalog.contracts import MAX_LEVEL, MAX_WIDTH
from columngate.footprint.contracts import KINDS
from columngate.values import Rejection, array, identifier, integer, object_fields


STEPS = {'native': 1, 'paired': 2}


def _charges(values):
    return [integer(sample, 'charge', -MAX_LEVEL, MAX_LEVEL)
            for sample in array(values, 'charges', MAX_WIDTH)]


def _window(fields):
    kind = fields['kind']
    if kind not in KINDS:
        raise Rejection('receiver kind must be wide or edge')
    start = integer(fields['start'], 'start', 0, MAX_WIDTH-1)
    stop = integer(fields['stop'], 'stop', 1, MAX_WIDTH)
    if stop <= start:
        raise Rejection('inspection window must have positive width')
    if kind == 'edge' and stop-start != 2:
        raise Rejection('edge receiver requires two nominal columns')
    return {'kind': kind, 'start': start, 'stop': stop}


def frame_input(data, with_mode=True):
    """A caller-chosen granularity, kept for explicit manual readouts."""
    wanted = ('exposure', 'certificate', 'mode', 'charges') if with_mode else \
        ('exposure', 'certificate', 'charges')
    data = object_fields(data, wanted, ('material',))
    mode = data.get('mode')
    if mode is not None and (not isinstance(mode, str) or mode not in STEPS):
        raise Rejection('readout mode must be native or paired')
    return {
        'exposure': identifier(data['exposure'], 'exposure'),
        'certificate': identifier(data['certificate'], 'certificate'),
        'mode': mode,
        'material': identifier(data.get('material', 'panel'), 'material'),
        'charges': _charges(data['charges']),
    }


def auto_input(data):
    """An automatic readout request: exposure, certificate, window and register.

    The caller supplies no mode.  The application selects one and locks it.
    """
    fields = object_fields(data, ('exposure', 'certificate', 'charges', 'kind', 'start', 'stop'),
                           ('material',))
    return {
        'exposure': identifier(fields['exposure'], 'exposure'),
        'certificate': identifier(fields['certificate'], 'certificate'),
        'material': identifier(fields.get('material', 'panel'), 'material'),
        'charges': _charges(fields['charges']),
        **_window(fields),
    }


def review_input(data):
    fields = object_fields(data, ('exposure', 'certificate', 'kind', 'start', 'stop'))
    return {
        'exposure': identifier(fields['exposure'], 'exposure'),
        'certificate': identifier(fields['certificate'], 'certificate'),
        **_window(fields),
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
