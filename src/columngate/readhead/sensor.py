"""Register the actual charge measurements in the selected read-out granularity."""

from columngate.values import Rejection

from .contracts import STEPS


def integrate(charges, mode):
    step = STEPS[mode]
    if not charges or len(charges) % step:
        raise Rejection('charge register does not fit the selected readhead')
    return [
        {'start': column, 'stop': column+step, 'sum': sum(charges[column:column+step])}
        for column in range(0, len(charges), step)
    ]


def trace(cells):
    if not cells:
        return {'sample_count': 0, 'coverage': None, 'charge_total': 0}
    return {
        'sample_count': len(cells),
        'coverage': [cells[0]['start'], cells[-1]['stop']],
        'charge_total': sum(cell['sum'] for cell in cells),
    }


def check_topology(frame):
    step = STEPS[frame['mode']]
    columns = frame['cells']
    expected = 0
    for cell in columns:
        if cell['start'] != expected or cell['stop'] != expected+step:
            return {'valid': False, 'gap_start': expected, 'seen': cell['start']}
        expected += step
    if expected != frame['width']:
        return {'valid': False, 'gap_start': expected, 'seen': None}
    return {'valid': True, 'gap_start': None, 'seen': None}
