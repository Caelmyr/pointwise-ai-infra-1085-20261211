"""Camera revisions, band geometry and shutter limits."""

from columngate.values import Rejection, array, identifier, integer, object_fields


MAX_WIDTH = 1024
MAX_ROWS = 4096
MAX_LEVEL = 10**8


def band_record(payload, width):
    band = object_fields(payload, ('band', 'start', 'stop', 'min_rows'), ('stripe_bps', 'quiet_span'))
    return {
        'band': identifier(band['band'], 'band'),
        'start': integer(band['start'], 'start', 0, width-2),
        'stop': integer(band['stop'], 'stop', 2, width),
        'min_rows': integer(band['min_rows'], 'min_rows', 2, MAX_ROWS),
        'stripe_bps': integer(band.get('stripe_bps', 7500), 'stripe_bps', 1, 10000),
        'quiet_span': integer(band.get('quiet_span', 8), 'quiet_span', 0, 2*MAX_LEVEL),
    }


def make_camera(payload):
    fields = object_fields(payload, ('camera', 'revision', 'width', 'bands'), ('mount',))
    width = integer(fields['width'], 'width', 2, MAX_WIDTH)
    entries = array(fields['bands'], 'bands', 64)
    bands = sorted((band_record(band, width) for band in entries), key=lambda band: band['start'])
    labels = set()
    position = 0
    for band in bands:
        if band['band'] in labels:
            raise Rejection('band identifiers must be unique')
        labels.add(band['band'])
        if band['start'] != position or band['stop'] <= position:
            raise Rejection('bands must cover the sensor without gaps or overlap')
        if band['stop'] % 2:
            raise Rejection('a band may not split a factory column pair')
        position = band['stop']
    if position != width:
        raise Rejection('bands must cover the entire sensor')
    return {
        'camera': identifier(fields['camera'], 'camera'),
        'revision': identifier(fields['revision'], 'revision'),
        'mount': identifier(fields.get('mount', 'operator'), 'mount'),
        'width': width,
        'bands': bands,
    }


def revision_ref(payload):
    params = object_fields(payload, ('camera', 'revision'))
    return identifier(params['camera'], 'camera'), identifier(params['revision'], 'revision')


def revision_pair(payload):
    params = object_fields(payload, ('camera', 'previous', 'current'))
    return (identifier(params['camera'], 'camera'), identifier(params['previous'], 'previous'),
            identifier(params['current'], 'current'))
