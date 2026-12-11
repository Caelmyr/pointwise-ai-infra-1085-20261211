"""Inspect the factory coverage and maintenance differences."""

from columngate.values import Rejection


def labels(card):
    return {band['band']: band for band in card['bands']}


def covered_bands(card, left, right):
    if not 0 <= left < right <= card['width']:
        raise Rejection('window lies outside the sensor')
    return [band for band in card['bands'] if band['start'] < right and band['stop'] > left]


def column_routes(card):
    routes = []
    for band in card['bands']:
        first, last = band['start'], band['stop']
        routes.append({
            'band': band['band'],
            'native': list(range(first, last)),
            'paired': [[column, column+2] for column in range(first, last, 2)],
            'dark_rows_required': band['min_rows'],
        })
    return routes


def changes(before, current):
    previous_bands = labels(before)
    current_bands = labels(current)
    altered = []
    for label in sorted(previous_bands.keys() & current_bands.keys()):
        old, new = previous_bands[label], current_bands[label]
        updates = {}
        for field in ('start', 'stop', 'min_rows', 'stripe_bps', 'quiet_span'):
            if old[field] != new[field]:
                updates[field] = [old[field], new[field]]
        if updates:
            altered.append({'band': label, 'changes': updates})
    return {
        'old_mount': before['mount'],
        'new_mount': current['mount'],
        'new_bands': sorted(current_bands.keys()-previous_bands.keys()),
        'retired_bands': sorted(previous_bands.keys()-current_bands.keys()),
        'altered_bands': altered,
    }
