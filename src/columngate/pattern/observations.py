"""Select independent complete lines and expose their input provenance."""

from collections import defaultdict


def resolve(rows):
    candidates = defaultdict(list)
    discarded = []
    for row in rows:
        witness = (row['frame'], row['line'])
        if row['masked'] or any(sample is None for sample in row['samples']):
            discarded.append({'source': row['source'], 'reason': 'masked_or_incomplete'})
        else:
            candidates[witness].append(row)
    lines = []
    duplicates = 0
    for identity, reports in sorted(candidates.items()):
        frame, line = identity
        kinds = {tuple(report['samples']) for report in reports}
        if len(kinds) != 1:
            discarded.extend({'source': report['source'], 'reason': 'conflicting_physical_line'}
                             for report in reports)
            continue
        sources = sorted(report['source'] for report in reports)
        duplicates += len(sources)-1
        lines.append({'frame': frame, 'line': line, 'sources': sources, 'samples': list(kinds.pop())})
    return lines, {'ignored': sorted(discarded, key=lambda item: item['source']), 'copies': duplicates}


def stripe_tendency(lines):
    """Measure how much within-line variation one fixed parity pattern explains.

    Each line is allowed its own zero point: the mean is removed before the
    projection.  The deviation vector is kept at integer scale (multiplied by
    the band width) so no rounding of the original samples is needed.  A single
    orientation and amplitude is fitted across the whole band, which is why an
    equal mix of both orientations cancels to zero.

    The returned ``intensity_bps`` is the fraction of all remaining within-line
    variation explained by that band-wide alternating pattern, in basis points.
    ``orientation`` names the absolute parity carrying the positive deviation.
    """
    rows = [line['samples'] for line in lines]
    if not rows:
        return {'intensity_bps': None, 'orientation': None,
                'rows': 0, 'columns': 0, 'variation': 0}
    width = len(rows[0])
    if any(len(samples) != width for samples in rows):
        return {'intensity_bps': None, 'orientation': None,
                'rows': len(rows), 'columns': width, 'variation': 0}
    variation = 0
    projection = 0
    for samples in rows:
        total = sum(samples)
        deviations = [width*value - total for value in samples]
        variation += sum(value*value for value in deviations)
        projection += sum(value if column % 2 == 0 else -value
                          for column, value in enumerate(deviations))
    lines_count = len(rows)
    if variation == 0:
        return {'intensity_bps': None, 'orientation': None,
                'rows': lines_count, 'columns': width, 'variation': 0}
    denominator = lines_count * width * variation
    # round(10000 * projection**2 / denominator), using integers only
    intensity = (20000*projection*projection + denominator) // (2*denominator)
    orientation = None
    if projection:
        orientation = 'even' if projection > 0 else 'odd'
    return {'intensity_bps': intensity, 'orientation': orientation,
            'rows': lines_count, 'columns': width, 'variation': variation}


def distribution(lines, maximum_span):
    catalog = []
    for line in lines:
        samples = line['samples']
        lower, upper = min(samples), max(samples)
        catalog.append({
            'frame': line['frame'], 'line': line['line'], 'sources': line['sources'],
            'low': lower, 'high': upper, 'inside': upper-lower <= maximum_span,
        })
    return catalog
