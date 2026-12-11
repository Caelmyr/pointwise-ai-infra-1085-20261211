"""Measure and replay the same physical inspection commands offline."""

from functools import partial
from math import ceil
import random
from time import perf_counter
import tracemalloc

from columngate.shell.actions import action
from columngate.shell.cabinet import blank_book
from columngate.values import Rejection, integer


def perform(book, name, payload):
    command, _ = action(name)
    return command(book, payload)


def fixture(call):
    call('camera-register', {'camera': 'depth-eye', 'revision': 'a', 'width': 8, 'bands': [
        {'band': 'field', 'start': 0, 'stop': 6, 'min_rows': 4},
        {'band': 'detail', 'start': 6, 'stop': 8, 'min_rows': 4},
    ]})
    call('dark-open', {'run': 'shutter', 'camera': 'depth-eye', 'revision': 'a', 'shutter': 'shield'})


def dark_lines(count, seed):
    rng = random.Random(seed)
    rows = []
    for index in range(count):
        for band, width in [('field', 6), ('detail', 2)]:
            level = rng.randint(-20, 20)
            noise = [level + rng.randint(-2, 2) for _ in range(width)]
            rows.append({
                'frame': f'shutter-{index}', 'line': index, 'band': band,
                'source': f'{band}-{index}', 'samples': noise,
            })
    return rows


def archive(call, chunks):
    for chunk in chunks:
        call('dark-add', {'run': 'shutter', 'lines': chunk})
    return call('dark-lock', {'run': 'shutter'})


def demo():
    book = blank_book()
    call = partial(perform, book)
    fixture(call)
    archive(call, [dark_lines(6, 124)])
    proof = call('certify', {'run': 'shutter', 'certificate': 'morning'})
    call('receiver-register', {'station': 'fixture-2', 'kind': 'edge', 'threshold': 4, 'min_width': 2})
    read = call('capture', {'exposure': 'panel-A', 'certificate': 'morning', 'mode': 'native',
                            'charges': [4, 5, 4, 5, 4, 5, 7, 0]})
    slip = call('receive', {'exposure': 'panel-A', 'station': 'fixture-2', 'slip': 'panel-edge',
                            'start': 6, 'stop': 8})
    return {'calibration': proof, 'readout': read, 'intake': slip,
            'verified': call('verify-slip', {'slip': 'panel-edge'})}


def bench(rows, passes):
    rows = integer(rows, 'rows', 4, 2048)
    passes = integer(passes, 'passes', 1, 300)
    call = partial(perform, blank_book())
    fixture(call)
    archive(call, [dark_lines(rows, 41)])
    timings = []
    tracemalloc.start()
    try:
        for _ in range(passes):
            start = perf_counter()
            survey = call('survey', {'run': 'shutter'})
            timings.append(perf_counter() - start)
            if survey['bands']['field']['support'] != rows:
                raise Rejection('survey lost expected lines', 500)
        _, memory = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    timings.sort()
    elapsed = sum(timings)
    return {
        'lines_per_survey': 2*rows, 'surveys': passes, 'elapsed_seconds': elapsed,
        'lines_per_second': 2*rows*passes/elapsed,
        'p95_survey_ms': 1000*timings[ceil(passes*0.95)-1], 'peak_bytes': memory,
    }


def evidence_signature(chunks):
    call = partial(perform, blank_book())
    fixture(call)
    receipt = archive(call, chunks)
    proof = call('certify', {'run': 'shutter', 'certificate': 'build'})
    return receipt['digest'], proof['digest']


def fuzz(trials, seed):
    trials = integer(trials, 'trials', 1, 1000)
    seed = integer(seed, 'seed', 0, 2**32-1)
    rng = random.Random(seed)
    largest = 0
    for trial in range(trials):
        lines = dark_lines(rng.randint(4, 40), rng.randrange(10**9))
        reference = evidence_signature([lines])
        mixed = lines + rng.sample(lines, rng.randrange(len(lines)))
        rng.shuffle(mixed)
        size = rng.randint(2, 13)
        pieces = [mixed[i:i+size] for i in range(0, len(mixed), size)]
        if evidence_signature(pieces) != reference:
            raise Rejection(f'evidence drift on trial {trial} with seed {seed}', 500)
        largest = max(largest, len(pieces))
    return {'trials': trials, 'seed': seed, 'largest_fragment_count': largest, 'matched': True}
