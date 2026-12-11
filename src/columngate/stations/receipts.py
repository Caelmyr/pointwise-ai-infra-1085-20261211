"""Bind a receiver's measurement to actual readout cells."""

from columngate.values import seal, select


REQUEST = ('slip', 'station', 'exposure', 'start', 'stop')


def issue(request, receiver, review):
    receipt = {
        **request,
        'receiver_digest': receiver['digest'],
        **select(receiver, ('kind', 'threshold', 'bench')),
        **select(review, ('readout_mode', 'source_digest', 'certificate', 'certificate_digest',
                          'cells', 'signal_check', 'band_clearance')),
    }
    receipt['digest'] = seal(receipt)
    return receipt


def unchanged(receipt):
    return receipt['digest'] == seal({key: value for key, value in receipt.items() if key != 'digest'})


def tally(slips):
    total = 0
    exposures = set()
    intervals = []
    for receipt in slips:
        exposures.add(receipt['exposure'])
        total += len(receipt['cells'])
        intervals.append({'exposure': receipt['exposure'], 'start': receipt['start'], 'stop': receipt['stop']})
    return {'slips': len(slips), 'exposures': sorted(exposures), 'read_groups': total, 'intervals': intervals}
