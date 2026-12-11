"""Assess whether an actual readout can satisfy one receiver window."""

from columngate.catalog import service as catalog
from columngate.pattern import service as pattern
from columngate.readhead import service as readhead
from columngate.values import Rejection, object_fields, select

from .contracts import window
from .window import coverage_complete, edge_signal, electrical_clearance, pick_cells, wide_signal


def evaluate(book, data):
    request = window(data)
    exposure = readhead.load(book, request['exposure'])
    proof = pattern.load(book, exposure['certificate'])
    if proof['digest'] != exposure['certificate_digest']:
        raise Rejection('exposure diagnostic binding does not match', 409)
    card = catalog.for_certificate(book, proof)
    start, stop = request['start'], request['stop']
    bands = catalog.between(card, start, stop)
    clearance = electrical_clearance(exposure, proof, bands)
    context = {
        **request, 'readout_mode': exposure['mode'], 'source_digest': exposure['digest'],
        'certificate': proof['certificate'], 'certificate_digest': proof['digest'],
        'band_clearance': clearance,
    }
    if request['kind'] == 'edge' and exposure['mode'] != 'native':
        return {**context, 'reason': 'needs_native', 'eligible': False, 'cells': []}
    if any(not band['eligible'] for band in clearance):
        return {**context, 'reason': 'unclean_columns', 'eligible': False, 'cells': []}
    cells = pick_cells(exposure, start, stop)
    if not cells:
        return {**context, 'reason': 'unaligned', 'eligible': False, 'cells': []}
    if not coverage_complete(cells, start, stop):
        return {**context, 'reason': 'unaligned', 'eligible': False, 'cells': []}
    measure = wide_signal if request['kind'] == 'wide' else edge_signal
    checks = measure(cells, request['threshold'])
    return {
        **context, 'eligible': checks['ok'], 'reason': 'supported' if checks['ok'] else 'below',
        'cells': cells, 'signal_check': checks,
    }


def prepare(book, request):
    evaluation = evaluate(book, request)
    fields = ('eligible', 'reason', 'readout_mode', 'certificate', 'certificate_digest',
              'source_digest', 'cells', 'band_clearance', 'signal_check')
    return {name: evaluation[name] for name in fields if name in evaluation}


def breakdown(book, data):
    assessment = evaluate(book, data)
    widths = {}
    for cell in assessment['cells']:
        size = cell['stop'] - cell['start']
        widths[str(size)] = widths.get(str(size), 0) + 1
    return {
        'exposure': assessment['exposure'], 'kind': assessment['kind'],
        'requested': [assessment['start'], assessment['stop']],
        'supported': [[cell['start'], cell['stop']] for cell in assessment['cells']],
        'width_counts': widths, 'reason': assessment['reason'],
    }


def compare_windows(book, data):
    request = object_fields(data, ('reference', 'candidate'))
    original = window(request['reference'])
    comparison = window(request['candidate'])
    if original['exposure'] != comparison['exposure']:
        raise Rejection('compare windows on the same physical exposure')
    before = evaluate(book, original)
    after = evaluate(book, comparison)
    seen_before = {(item['start'], item['stop']) for item in before['cells']}
    seen_after = {(item['start'], item['stop']) for item in after['cells']}
    return {
        'exposure': before['exposure'], 'certificate': before['certificate'],
        'reference': select(before, ('start', 'stop', 'eligible', 'reason')),
        'candidate': select(after, ('start', 'stop', 'eligible', 'reason')),
        'shared_read_groups': [list(interval) for interval in sorted(seen_before & seen_after)],
        'new_read_groups': [list(interval) for interval in sorted(seen_after - seen_before)],
        'omitted_read_groups': [list(interval) for interval in sorted(seen_before - seen_after)],
    }


def station_measurements(book, data):
    review = evaluate(book, data)
    response = select(review, ('exposure', 'certificate', 'readout_mode', 'reason', 'eligible'))
    marks = []
    for cell in review['cells']:
        count = cell['stop'] - cell['start']
        required = count * review['threshold'] if review['kind'] == 'wide' else None
        marks.append({
            'physical_start': cell['start'], 'physical_stop': cell['stop'], 'sum': cell['sum'],
            'width': count, 'required_sum': required,
            'above_required': cell['sum'] - required if required is not None else None,
        })
    return {**response, 'measurements': marks, 'signal': review.get('signal_check')}


def limits(book, data):
    evaluation = evaluate(book, data)
    samples = evaluation['cells']
    supported = None
    if samples:
        if evaluation['kind'] == 'wide':
            supported = min(cell['sum']//(cell['stop']-cell['start']) for cell in samples)
        else:
            supported = samples[0]['sum']-samples[1]['sum']
    return {
        'exposure': evaluation['exposure'], 'reason': evaluation['reason'],
        'requested_threshold': evaluation['threshold'], 'highest_integer_limit': supported,
        'available_groups': len(samples), 'unit': 'contrast' if evaluation['kind']=='edge' else 'per_column',
    }
