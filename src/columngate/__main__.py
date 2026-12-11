"""ColumnGate field commands."""

import argparse
import os
from pathlib import Path
import sys

from columngate.shell.actions import CHANGES, INSPECTIONS, decode, descriptors, run
from columngate.shell.cabinet import FileCabinet
from columngate.shell.server import serve
from columngate.values import Rejection, encode


def parser():
    options = argparse.ArgumentParser(prog='columngate')
    options.add_argument('--cabinet', default=os.getenv('COLUMN_CABINET', 'inspection.json'))
    commands = options.add_subparsers(dest='tool', required=True)
    operation = commands.add_parser('op', help='operate the camera or receiving stand')
    operation.add_argument('action', choices=sorted(CHANGES.keys() | INSPECTIONS.keys()))
    operation.add_argument('request', help='JSON object, @filename, or - for stdin')
    listener = commands.add_parser('serve', help='open the JSON endpoint')
    listener.add_argument('--host', default='127.0.0.1')
    listener.add_argument('--port', default=22291, type=int)
    commands.add_parser('routes', help='list business endpoints')
    commands.add_parser('demo', help='walk through a normal camera-to-receiver flow')
    benchmark = commands.add_parser('bench', help='time surveying a shutter run')
    benchmark.add_argument('--rows', type=int, default=256)
    benchmark.add_argument('--passes', type=int, default=10)
    fuzz = commands.add_parser('fuzz', help='retry archived rows across shuffled batches')
    fuzz.add_argument('--trials', type=int, default=25)
    fuzz.add_argument('--seed', type=int, default=12)
    return options


def payload(argument):
    if argument == '-':
        return decode(sys.stdin.buffer.read())
    if argument.startswith('@'):
        return decode(Path(argument[1:]).read_bytes())
    return decode(argument)


def execute(args):
    if args.tool == 'op':
        return run(FileCabinet(args.cabinet), args.action, payload(args.request))
    if args.tool == 'routes':
        return descriptors()
    from columngate import exercises

    if args.tool == 'demo':
        return exercises.demo()
    if args.tool == 'bench':
        return exercises.bench(args.rows, args.passes)
    return exercises.fuzz(args.trials, args.seed)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.tool == 'serve':
            serve(args.cabinet, args.host, args.port)
        else:
            print(encode(execute(args)))
    except (Rejection, OSError) as error:
        print(encode({'error': str(error)}), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
