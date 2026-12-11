"""Issue repeatable inspection certificates from frozen dark runs."""

from columngate.catalog import service as catalog
from columngate.darkroom import service as darkroom
from columngate.values import Rejection, exact_replay, seal, select

from .contracts import certificate_ref, compare_input, publish_input, qualify_input, survey_input
from .observations import distribution, resolve, stripe_tendency


def grade_band(config, lines):
    ranges = distribution(lines, config['quiet_span'])
    stripe = stripe_tendency(lines)
    intensity = stripe['intensity_bps']
    if len(ranges) < config['min_rows'] or intensity is None:
        # Insufficient independent evidence, or no decidable within-row change.
        condition = 'unknown'
    elif intensity >= config['stripe_bps']:
        condition = 'stripe'
    elif all(row['inside'] for row in ranges):
        condition = 'clean'
    else:
        condition = 'noisy'
    return {'grade': condition, 'ranges': ranges,
            'stripe_intensity_bps': intensity,
            'stripe_orientation': stripe['orientation'],
            'stripe_required_bps': config['stripe_bps']}


def prepare(book, key):
    dark = darkroom.load(book, key)
    if not dark['locked']:
        raise Rejection('dark run must be locked first', 409)
    card = catalog.for_certificate(book, dark)
    results = {}
    for config in card['bands']:
        label = config['band']
        lines, metadata = resolve(darkroom.evidence(book, key, label))
        report = grade_band(config, lines)
        results[label] = {
            'start': config['start'], 'stop': config['stop'], 'support': len(lines),
            'required': config['min_rows'], **report, **metadata,
        }
    return {
        'run': key, 'run_digest': dark['digest'], 'fixture_digest': card['digest'],
        'camera': card['camera'], 'revision': card['revision'], 'bands': results,
    }


def survey(book, data):
    return prepare(book, survey_input(data))


def publish(book, data):
    code, run = publish_input(data)
    old = book['certificates'].get(code)
    if old is not None:
        exact_replay('certificate run', old['run'], run)
        return old
    certificate = {'certificate': code, **prepare(book, run)}
    certificate['digest'] = seal(certificate)
    book['certificates'][code] = certificate
    return certificate


def load(book, code):
    current = book['certificates'].get(code)
    if current is None:
        raise Rejection(f'certificate {code} not found', 404)
    return current


def inspect(book, data):
    return load(book, certificate_ref(data))


def compare(book, data):
    first, second = compare_input(data)
    old, new = load(book, first), load(book, second)
    if old['camera'] != new['camera']:
        raise Rejection('cannot compare certificates of different cameras')
    changes = []
    old_bands, new_bands = old['bands'], new['bands']
    for label in sorted(old_bands.keys() | new_bands.keys()):
        previous = old_bands.get(label)
        current = new_bands.get(label)
        before = select(previous, ('grade', 'support')) if previous else None
        after = select(current, ('grade', 'support')) if current else None
        if before != after:
            changes.append({'band': label, 'before': before, 'after': after})
    return {'previous': first, 'current': second, 'changes': changes}


def band_result(book, data):
    certificate, label = qualify_input(data)
    proof = load(book, certificate)
    if label not in proof['bands']:
        raise Rejection(f'band {label} is absent from the certificate', 404)
    return {'certificate': certificate, 'band': label, 'result': proof['bands'][label]}


def audit_certificate(book, data):
    proof = inspect(book, data)
    archived = darkroom.load(book, proof['run'])
    evidence_status = darkroom.verify(book, {'run': archived['run']})
    payload = {key: value for key, value in proof.items() if key != 'digest'}
    bands = []
    for label, current in sorted(proof['bands'].items()):
        bands.append({
            'band': label, 'grade': current['grade'], 'support': current['support'],
            'source_only_reports': current['copies'], 'excluded': len(current['ignored']),
        })
    return {
        'certificate': proof['certificate'], 'archive': proof['run'],
        'seal_valid': seal(payload) == proof['digest'],
        'source_valid': evidence_status['report_integrity'] and archived['digest'] == proof['run_digest'],
        'fixture_valid': evidence_status['fixture_integrity'] and archived['fixture_digest'] == proof['fixture_digest'],
        'bands': bands,
    }


def revision_certificates(book, data):
    card = catalog.inspect(book, data)
    eligible = []
    for key, report in sorted(book['certificates'].items()):
        if report['fixture_digest'] == card['digest']:
            eligible.append({
                'certificate': key, 'run': report['run'], 'digest': report['digest'],
                'unknown_bands': sorted(label for label, band in report['bands'].items()
                                        if band['grade'] == 'unknown'),
            })
    return {'camera': card['camera'], 'revision': card['revision'], 'certificates': eligible}
