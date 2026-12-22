PERIOD = 251
MULTIPLIER = 31
OFFSET = 7
BLOCK_PERIODS = 4096
BLOCK_BYTES = PERIOD * BLOCK_PERIODS


def payload_period():
    return bytes(((index * MULTIPLIER) + OFFSET) % PERIOD for index in range(PERIOD))


def expected_bytes(offset, length):
    period = payload_period()
    start = offset % PERIOD
    repeated = period * (length // PERIOD + 2)
    return repeated[start : start + length]


def first_difference(path, offset, length):
    expected = expected_bytes(offset, length)
    with open(path, "rb") as source:
        source.seek(offset)
        actual = source.read(length)
    if len(actual) != length:
        return offset + len(actual)
    if actual == expected:
        return None
    return offset + next(index for index in range(length) if actual[index] != expected[index])
