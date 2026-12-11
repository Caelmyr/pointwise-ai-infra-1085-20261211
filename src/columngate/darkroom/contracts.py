"""Line evidence supplied with the shutter closed."""

from columngate.catalog.contracts import MAX_LEVEL, MAX_ROWS, MAX_WIDTH
from columngate.values import Rejection, array, identifier, integer, object_fields


def exposure_setup(data):
    values = object_fields(data, ('run', 'camera', 'revision', 'shutter'))
    return {key: identifier(value, key) for key, value in values.items()}


def run_ref(data):
    return identifier(object_fields(data, ('run',))['run'], 'run')


def line_row(data):
    fields = object_fields(data, ('source', 'frame', 'line', 'band', 'samples'), ('masked',))
    masked = fields.get('masked', False)
    if type(masked) is not bool:
        raise Rejection('masked must be a Boolean')
    samples = array(fields['samples'], 'samples', MAX_WIDTH)
    if not masked:
        samples = [None if value is None else integer(value, 'sample', -MAX_LEVEL, MAX_LEVEL)
                   for value in samples]
    return {
        'source': identifier(fields['source'], 'source'),
        'frame': identifier(fields['frame'], 'frame'),
        'line': integer(fields['line'], 'line', 0, MAX_ROWS-1),
        'band': identifier(fields['band'], 'band'),
        'samples': [] if masked else samples,
        'masked': masked,
    }


def upload(data):
    fields = object_fields(data, ('run', 'lines'))
    return identifier(fields['run'], 'run'), [line_row(row) for row in array(fields['lines'], 'lines', MAX_ROWS)]


def line_ref(data):
    fields = object_fields(data, ('run', 'frame', 'line'))
    return (identifier(fields['run'], 'run'), identifier(fields['frame'], 'frame'),
            integer(fields['line'], 'line', 0, MAX_ROWS-1))
