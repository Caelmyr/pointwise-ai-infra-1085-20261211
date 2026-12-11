"""Pick the one readout granularity a receiver request can actually satisfy.

The decision is made before the shutter is consumed and is never revisited.
A native readout only serves bands proven clean.  A paired readout may also
serve a band with a confirmed fixed column stripe, because summing each fixed
physical pair cancels the alternating component; it can never serve an edge
receiver, which needs two independent native columns.
"""

from columngate.values import Rejection


STEP = {'native': 1, 'paired': 2}


def covering(card, start, stop):
    return [band for band in card['bands'] if band['start'] < stop and band['stop'] > start]


def aligned(mode, start, stop):
    step = STEP[mode]
    return start % step == 0 and stop % step == 0


def decide(card, proof, kind, start, stop):
    """Return the single usable mode, or a refusal with an explicit reason."""
    if not 0 <= start < stop <= card['width']:
        raise Rejection('window lies outside the sensor')
    bands = covering(card, start, stop)
    native_clear = all(proof['bands'][band['band']]['grade'] == 'clean' for band in bands)
    paired_clear = all(proof['bands'][band['band']]['grade'] in ('clean', 'stripe')
                       for band in bands)
    native_allowed = native_clear and aligned('native', start, stop)
    paired_allowed = (kind != 'edge' and paired_clear and aligned('paired', start, stop))
    common = {'bands': [band['band'] for band in bands],
              'native_allowed': native_allowed, 'paired_allowed': paired_allowed}
    if native_allowed:
        return {'mode': 'native', 'reason': 'native_clean', **common}
    if paired_allowed:
        return {'mode': 'paired', 'reason': 'paired_suppresses_confirmed_stripe', **common}
    if kind == 'edge':
        reason = 'unaligned' if native_clear else 'needs_native'
    else:
        reason = 'unclean_columns' if not (native_clear or paired_clear) else 'unaligned'
    return {'mode': None, 'reason': reason, **common}


def require(card, proof, kind, start, stop):
    selection = decide(card, proof, kind, start, stop)
    if selection['mode'] is None:
        raise Rejection(f'no readout mode can serve the request: {selection["reason"]}', 409)
    return selection
