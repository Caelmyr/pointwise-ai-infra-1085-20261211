"""One command table for equipment clients and local operators."""

import json

from columngate.catalog import service as catalog
from columngate.darkroom import service as darkroom
from columngate.footprint import service as footprint
from columngate.pattern import service as pattern
from columngate.readhead import service as readhead
from columngate.stations import service as stations
from columngate.values import Rejection


INSPECTIONS = {
    'camera': catalog.inspect, 'column-routes': catalog.routes, 'camera-list': catalog.inventory,
    'column-lookup': catalog.lookup_columns,
    'camera-diff': catalog.compare, 'dark-status': darkroom.status, 'dark-line': darkroom.trace,
    'dark-verify': darkroom.verify, 'dark-worklist': darkroom.worklist,
    'survey': pattern.survey, 'certificate': pattern.inspect, 'diagnosis-diff': pattern.compare,
    'revision-certificates': pattern.revision_certificates,
    'certificate-audit': pattern.audit_certificate,
    'band-report': pattern.band_result, 'readout': readhead.show, 'readouts': readhead.inventory,
    'readout-capacity': readhead.readout_capacity, 'capture-review': readhead.review,
    'electrical-report': readhead.electrical_report,
    'readout-segment': readhead.readout_segment, 'material-readouts': readhead.by_material,
    'verify-readout': readhead.verify, 'evaluate': footprint.evaluate, 'window-map': footprint.breakdown,
    'window-limits': footprint.limits,
    'compare-windows': footprint.compare_windows, 'measure-window': footprint.station_measurements,
    'receiver': stations.inspect, 'slip': stations.slip, 'intake': stations.ledger,
    'verify-receiver': stations.verify_receiver_geometry,
    'exposure-receipts': stations.exposure_receipts, 'verify-intake': stations.verify_intake,
    'receiver-preview': stations.station_preview,
    'verify-slip': stations.verify,
}
CHANGES = {
    'camera-register': catalog.register, 'dark-open': darkroom.open_run, 'dark-add': darkroom.add,
    'dark-lock': darkroom.freeze, 'certify': pattern.publish, 'capture': readhead.capture,
    'receiver-register': stations.register, 'receive': stations.receive,
}


def action(op):
    if op in INSPECTIONS:
        return INSPECTIONS[op], False
    if op in CHANGES:
        return CHANGES[op], True
    raise Rejection(f'unknown action {op}', 404)


def run(cabinet, op, request):
    job, write = action(op)
    with cabinet.access(write) as book:
        return job(book, request)


def descriptors():
    return {'api_prefix': '/api/', 'inspect': sorted(INSPECTIONS), 'change': sorted(CHANGES)}


def decode(data):
    def pairs(items):
        mapped = {}
        for key, value in items:
            if key in mapped:
                raise Rejection(f'duplicate JSON field {key}', 400)
            mapped[key] = value
        return mapped

    def reject_constant(constant):
        raise Rejection(f'nonfinite number {constant}', 400)

    try:
        request = json.loads(data, object_pairs_hook=pairs, parse_constant=reject_constant)
    except Rejection:
        raise
    except (ValueError, UnicodeError, RecursionError) as error:
        raise Rejection('invalid JSON document', 400) from error
    if not isinstance(request, dict):
        raise Rejection('request document must be an object', 400)
    return request
