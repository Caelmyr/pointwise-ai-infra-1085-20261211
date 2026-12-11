"""Requested detector windows use absolute half-open column bounds."""

from columngate.catalog.contracts import MAX_LEVEL, MAX_WIDTH
from columngate.values import Rejection, identifier, integer, object_fields


KINDS = ('wide', 'edge')


def window(data):
    fields = object_fields(data, ('exposure', 'kind', 'start', 'stop', 'threshold'))
    kind = fields['kind']
    if kind not in KINDS:
        raise Rejection('receiver kind must be wide or edge')
    start = integer(fields['start'], 'start', 0, MAX_WIDTH-1)
    stop = integer(fields['stop'], 'stop', 1, MAX_WIDTH)
    if stop <= start:
        raise Rejection('inspection window must have positive width')
    if kind == 'edge' and stop-start != 2:
        raise Rejection('edge receiver requires two nominal columns')
    return {
        'exposure': identifier(fields['exposure'], 'exposure'),
        'kind': kind, 'start': start, 'stop': stop,
        'threshold': integer(fields['threshold'], 'threshold', 0, 2*MAX_LEVEL),
    }
