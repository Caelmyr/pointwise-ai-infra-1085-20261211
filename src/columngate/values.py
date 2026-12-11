"""Wire values and identities shared by the detector workflows."""

import hashlib
import json
import re


class Rejection(ValueError):
    def __init__(self, reason, status=422):
        super().__init__(reason)
        self.status = status


def identifier(value, label):
    if not isinstance(value, str) or re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,47}", value) is None:
        raise Rejection(f"invalid {label}")
    return value


def integer(value, label, minimum, maximum):
    if type(value) is not int or value < minimum or value > maximum:
        raise Rejection(f"{label} must be an integer between {minimum} and {maximum}")
    return value


def array(value, label, limit):
    if not isinstance(value, list) or len(value) > limit:
        raise Rejection(f"{label} must be an array with at most {limit} entries")
    return value


def object_fields(value, mandatory, optional=()):
    if not isinstance(value, dict):
        raise Rejection("request must be a JSON object")
    missing = set(mandatory).difference(value)
    if missing:
        raise Rejection(f"missing fields {', '.join(sorted(missing))}")
    extras = set(value).difference(mandatory, optional)
    if extras:
        raise Rejection(f"unknown fields {', '.join(sorted(extras))}")
    return value


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False)


def seal(value):
    return hashlib.sha256(encode(value).encode("utf-8")).hexdigest()


def select(mapping, names):
    return {name: mapping[name] for name in names}


def exact_replay(name, persisted, offered):
    if persisted != offered:
        raise Rejection(f"{name} was already registered with different input", 409)
