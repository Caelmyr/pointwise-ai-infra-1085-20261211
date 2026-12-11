"""Crash-safe local cabinet and whole-command serialization."""

from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from columngate.values import Rejection, encode


COLLECTIONS = ('cameras', 'dark_runs', 'certificates', 'exposures', 'receivers', 'slips')
FORMAT = 1


def blank_book():
    return {'format': FORMAT, **{name: {} for name in COLLECTIONS}}


class FileCabinet:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = self.path.with_name(self.path.name + '.lock')

    @contextmanager
    def access(self, write):
        with self.lock.open('a+b') as lease:
            fcntl.flock(lease.fileno(), fcntl.LOCK_EX if write else fcntl.LOCK_SH)
            try:
                book = self.load()
                yield book
                if write:
                    self.commit(book)
            finally:
                fcntl.flock(lease.fileno(), fcntl.LOCK_UN)

    def load(self):
        try:
            serialized = self.path.read_text(encoding='utf-8')
        except FileNotFoundError:
            return blank_book()
        except UnicodeError as error:
            raise Rejection('cabinet has invalid encoding', 500) from error
        try:
            book = json.loads(serialized)
        except (ValueError, RecursionError) as error:
            raise Rejection('cabinet cannot be decoded', 500) from error
        if not isinstance(book, dict) or book.get('format') != FORMAT:
            raise Rejection('cabinet format is unsupported', 500)
        for name in COLLECTIONS:
            if not isinstance(book.get(name), dict):
                raise Rejection(f'cabinet collection {name} is missing', 500)
        return book

    def commit(self, book):
        scratch = None
        try:
            with NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.path.parent,
                                    prefix='pending-', delete=False) as stream:
                scratch = Path(stream.name)
                stream.write(encode(book))
                stream.write('\n')
                stream.flush()
                os.fsync(stream.fileno())
            scratch.replace(self.path)
            fd = os.open(self.path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            if scratch is not None:
                scratch.unlink(missing_ok=True)
