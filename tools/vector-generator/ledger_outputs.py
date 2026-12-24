def journal_records(outputs, kind=None):
    return [record for output in outputs if output["kind"] == "commitJournal" for record in output["records"] if kind in (None, record["kind"])]


def traced(outputs, event):
    return [output for output in outputs if output["kind"] == "emitTrace" and output["event"] == event]


def sent(outputs, message_type):
    return [output["message"] for output in outputs if output["kind"] == "sendControlMessage" and output["message"]["type"] == message_type]


def given(outputs, kind):
    return [output for output in outputs if output["kind"] == kind]


def acknowledged_chunks(message):
    return {(entry["entryIndex"], index) for entry in message["acknowledgements"] for first, last in entry["chunkIndexRanges"] for index in range(first, last + 1)}


def started_timers(outputs):
    return {output["timerName"] for output in outputs if output["kind"] == "startTimer"}
