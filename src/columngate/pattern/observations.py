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
