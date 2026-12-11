"""Register immutable camera revisions and resolve their physical bands."""

from columngate.values import Rejection, array, exact_replay, identifier, integer, object_fields, seal, select

from .contracts import make_camera, revision_pair, revision_ref
from .geometry import changes, column_routes, covered_bands, labels


def load(book, camera, revision):
    card = book['cameras'].get(camera, {}).get(revision)
    if card is None:
        raise Rejection(f'camera {camera} revision {revision} unavailable', 404)
    return card


def register(book, data):
    card = make_camera(data)
    camera, revision = card['camera'], card['revision']
    card['digest'] = seal(card)
    revisions = book['cameras'].setdefault(camera, {})
    old = revisions.get(revision)
    if old is not None:
        exact_replay('fixture revision', old, card)
        return old
    revisions[revision] = card
    return card


def inspect(book, data):
    return load(book, *revision_ref(data))


def inventory(book, data):
    camera = identifier(object_fields(data, ('camera',))['camera'], 'camera')
    return {'camera': camera, 'revisions': [
        {'name': key, 'mount': card['mount'], 'width': card['width'], 'digest': card['digest']}
        for key, card in sorted(book['cameras'].get(camera, {}).items())
    ]}


def routes(book, data):
    card = inspect(book, data)
    return {'camera': card['camera'], 'revision': card['revision'], 'bands': column_routes(card)}


def compare(book, data):
    camera, previous, current = revision_pair(data)
    return {
        'camera': camera, 'previous': previous, 'current': current,
        **changes(load(book, camera, previous), load(book, camera, current)),
    }


def for_certificate(book, certificate):
    camera = load(book, certificate['camera'], certificate['revision'])
    if camera['digest'] != certificate['fixture_digest']:
        raise Rejection('certificate fixture fingerprint does not match', 409)
    return camera


def bands(card):
    return labels(card)


def between(card, start, stop):
    return covered_bands(card, start, stop)


def lookup_columns(book, data):
    request = object_fields(data, ('camera', 'revision', 'columns'))
    card = inspect(book, select(request, ('camera', 'revision')))
    fields = array(request['columns'], 'columns', card['width'])
    lookup = {}
    for column in fields:
        index = integer(column, 'column', 0, card['width']-1)
        if index in lookup:
            continue
        band = between(card, index, index+1)[0]
        pair_start = index - index % 2
        lookup[index] = {'band': band['band'], 'native': index, 'factory_pair': [pair_start, pair_start+2]}
    return {'camera': card['camera'], 'revision': card['revision'], 'columns': list(lookup.values())}
