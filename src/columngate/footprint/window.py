"""Extract physical read groups and inspect signal limits."""


def step(frame):
    return 1 if frame['mode'] == 'native' else 2


def group_boundaries(frame, start, stop):
    """Absolute boundaries of the physical read groups a window would use.

    A paired read group is a fixed factory pair ``[2k, 2k+2)``.  A window may
    only use groups it fully contains; partial columns of a group are never
    converted into independent readings, and a group may not be moved or
    relabelled to fit.
    """
    if start % 2 or stop % 2:
        return None
    return [[column, column+2] for column in range(start, stop, 2)]


def pick_cells(frame, start, stop):
    pitch = step(frame)
    length = stop-start
    if start % pitch or stop % pitch or length % pitch:
        return None
    first = start // pitch
    return frame['cells'][first:first+length//pitch]


def coverage_complete(cells, start, stop):
    """Every requested column must be inside an observed group, at the right boundary."""
    if cells is None:
        return False
    if not cells:
        return start == stop
    return cells[0]['start'] == start and cells[-1]['stop'] == stop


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
    if any(cell['stop']-cell['start'] != 1 for cell in cells):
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
