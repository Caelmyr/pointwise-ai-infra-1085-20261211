"""References to closed evidence and published decisions."""

from columngate.values import identifier, object_fields


def survey_input(data):
    fields = object_fields(data, ('run',))
    return identifier(fields['run'], 'run')


def publish_input(data):
    fields = object_fields(data, ('certificate', 'run'))
    return identifier(fields['certificate'], 'certificate'), identifier(fields['run'], 'run')


def certificate_ref(data):
    return identifier(object_fields(data, ('certificate',))['certificate'], 'certificate')


def compare_input(data):
    fields = object_fields(data, ('left', 'right'))
    return identifier(fields['left'], 'left'), identifier(fields['right'], 'right')


def qualify_input(data):
    fields = object_fields(data, ('certificate', 'band'))
    return identifier(fields['certificate'], 'certificate'), identifier(fields['band'], 'band')
