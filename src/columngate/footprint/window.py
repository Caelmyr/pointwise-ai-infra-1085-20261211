"""Extract physical read groups and inspect signal limits."""


def pick_cells(frame, start, stop):
    pitch = 1 if frame['mode'] == 'native' else 2
    length = stop-start
    if length % pitch:
        return None
    first = start // pitch
    return frame['cells'][first:first+length//pitch]


def wide_signal(cells, threshold):
    incomplete = []
    for cell in cells:
        span = cell['stop']-cell['start']
        if cell['sum'] < threshold * span:
            incomplete.append([cell['start'], cell['stop']])
    return {'metric': 'minimum_per_column', 'offending': incomplete, 'ok': not incomplete}


def edge_signal(cells, threshold):
    if len(cells) != 2:
        return {'metric': 'left_minus_right', 'difference': None, 'ok': False}
    delta = cells[0]['sum'] - cells[1]['sum']
    return {'metric': 'left_minus_right', 'difference': delta, 'ok': delta >= threshold}


def electrical_clearance(frame, proof, bands):
    accepted = {'clean'} if frame['mode'] == 'native' else {'clean', 'stripe'}
    ordered = []
    for band in bands:
        label = band['band']
        state = proof['bands'][label]['grade']
        ordered.append({'band': label, 'grade': state, 'eligible': state in accepted})
    return ordered
