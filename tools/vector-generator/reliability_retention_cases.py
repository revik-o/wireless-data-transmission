from reliability_builder import CONTROL, cancel_timer, ended, plain, record, send, start_timer, trace
from reliability_messages import FIRST_ENTRY, SECOND_ENTRY, pause
from reliability_receiver_cases import OFFER_WITHOUT_TOTAL, committed, receiver_builder
from reliability_receiver_flow_cases import ready_with_two_entries
from reliability_receiver_lifecycle_cases import ACCEPTED, FIRST_RUN_UPTIME, stored_records

RETENTION_MILLISECONDS = 900000
PERSIST_MILLISECONDS = 60000
CHECK_MILLISECONDS = 10000
ONE_DAY_MILLISECONDS = 86400000
SPACE_SHORT_BYTES = 1000
BYTES_STILL_TO_ALLOCATE = 6144
TIMER_NAMES = ("retentionPersist", "freeSpaceCheck", "retention")
TIMER_ORDER = {name: position for position, name in enumerate(TIMER_NAMES)}
EXPIRED_RECORD = {"outcome": "failed", "errorCode": "transferExpired", "decision": "accepted"}


def receiver_started(identifier, title, *more_records, consumed=0):
    builder = receiver_builder(identifier, title)
    records = stored_records(OFFER_WITHOUT_TOTAL, (FIRST_ENTRY, SECOND_ENTRY), *more_records)
    builder.step("started", "waitingForSender", [start_timer("retention", RETENTION_MILLISECONDS - consumed, "uptime"), start_timer("retentionPersist", PERSIST_MILLISECONDS, "uptime")], records=records, uptimeMilliseconds=FIRST_RUN_UPTIME, via="otherwise")
    builder.retention_start = FIRST_RUN_UPTIME
    builder.consumed_before = consumed
    return builder


def lose_the_session(builder):
    builder.step("sessionClosed", "waitingForSender", [trace("sessionClosed", streamIndex=0, reason="peerClosed"), start_timer("retention", RETENTION_MILLISECONDS, "uptime"), start_timer("retentionPersist", PERSIST_MILLISECONDS, "uptime")], sessionIdentifier=CONTROL, reason="peerClosed", via="in resuming, receiving")
    builder.retention_start = builder.time + builder.uptime_offset
    builder.consumed_before = 0
    return builder


def timer_due(builder, name):
    clock, due = builder.timer_dues[name]
    return due if clock == "uptime" else due + builder.uptime_offset


def tick_persist(builder):
    consumed = builder.consumed_before + timer_due(builder, "retentionPersist") - builder.retention_start
    builder.step("timerFired", "waitingForSender", [builder.commit(record("retentionConsumed", retentionMilliseconds=consumed)), start_timer("retentionPersist", PERSIST_MILLISECONDS, "uptime")], timerName="retentionPersist")
    committed(builder, builder.commits, "waitingForSender", after=0)


def check_space(builder):
    builder.step("timerFired", "waitingForSender", [plain("checkFreeSpace")], timerName="freeSpaceCheck")
    builder.step("freeSpaceChecked", "waitingForSender", [trace("storageChecked", availableBytes=SPACE_SHORT_BYTES), start_timer("freeSpaceCheck", CHECK_MILLISECONDS)], availableBytes=SPACE_SHORT_BYTES, bytesStillToAllocate=BYTES_STILL_TO_ALLOCATE)


def run_until_expiry(builder):
    while True:
        waiting = sorted((due, TIMER_ORDER[name]) for name in builder.timer_dues if name in TIMER_ORDER for due in [timer_due(builder, name)])
        name = TIMER_NAMES[waiting[0][1]]
        if name == "retention":
            break
        tick_persist(builder) if name == "retentionPersist" else check_space(builder)
    final = builder.commit(record("transferEnded", **EXPIRED_RECORD))
    builder.step("timerFired", "ending", [plain("deletePartFiles", allWithoutOutcome=True), final], timerName="retention")
    return committed(builder, final["commitIdentifier"], "failed", [trace("transferFailed", errorCode="transferExpired"), ended("failed", "transferExpired")])


def network_loss():
    builder = lose_the_session(ready_with_two_entries("receiver-expiry-after-a-network-loss-or-a-killed-sender", "The control session is lost and the sender never returns (short and long network loss, sender killed): after exactly 15 minutes of retention time the transfer fails with transferExpired and the partial files are deleted"))
    run_until_expiry(builder)
    return [builder]


def restart_and_used_up():
    killed = receiver_started("receiver-expiry-after-a-restart-of-the-receiver", "The receiver was killed, force-stopped, updated or rebooted with 5 minutes of retention time consumed: it expires 10 more minutes of retention time after the start", record("retentionConsumed", retentionMilliseconds=300000), consumed=300000)
    run_until_expiry(killed)
    soon = receiver_started("receiver-expiry-1-ms-after-the-start-of-an-almost-used-up-transfer", "A transfer with 1 ms of retention time left expires 1 ms after the receiver starts", record("retentionConsumed", retentionMilliseconds=RETENTION_MILLISECONDS - 1), consumed=RETENTION_MILLISECONDS - 1)
    run_until_expiry(soon)
    used = receiver_builder("receiver-expiry-at-the-start-when-the-retention-time-is-used-up", "A receiver that starts with 15 minutes of retention time consumed, after the transfer expired while the app was not running, ends it at once with transferExpired")
    final = used.commit(record("transferEnded", **EXPIRED_RECORD))
    used.step("started", "ending", [plain("deletePartFiles", allWithoutOutcome=True), final], records=stored_records(OFFER_WITHOUT_TOTAL, (FIRST_ENTRY, SECOND_ENTRY), record("retentionConsumed", retentionMilliseconds=RETENTION_MILLISECONDS)), uptimeMilliseconds=FIRST_RUN_UPTIME, via="retention time used up")
    committed(used, final["commitIdentifier"], "failed", [trace("transferFailed", errorCode="transferExpired"), ended("failed", "transferExpired")])
    return [killed, soon, used]


def sleep_and_clock_jumps():
    builder = lose_the_session(ready_with_two_entries("receiver-expiry-ignores-sleep-and-clock-jumps", "A sleep of a day and a jump of the monotonic and wall clocks consume no retention time: the uptime clock decides, and the transfer expires 15 minutes of uptime after the session was lost"))
    uptime = builder.time + builder.uptime_offset
    builder.step("networkChanged", "waitingForSender", [trace("networkChanged")], after=ONE_DAY_MILLISECONDS, uptimeMilliseconds=uptime + 1000)
    builder.step("networkChanged", "waitingForSender", [trace("networkChanged")], after=3 * ONE_DAY_MILLISECONDS, uptimeMilliseconds=uptime + 2000)
    run_until_expiry(builder)
    return [builder]


def pause_cases():
    closed = receiver_started("receiver-expiry-with-a-user-pause-and-no-session", "A user pause does not stop retention time while no session is open: the paused transfer expires after 15 minutes", record("pauseChanged", pausedBy="receiver", reasons=["userRequested"]))
    run_until_expiry(closed)
    opened = receiver_started("receiver-no-expiry-with-a-user-pause-and-an-open-session", "A user pause with the control session open consumes no retention time: a day later the transfer is still paused and nothing expires", record("pauseChanged", pausedBy="receiver", reasons=["userRequested"]))
    opened.step("sessionOpened", "waitingForSender", [cancel_timer("retention"), cancel_timer("retentionPersist"), opened.commit(record("retentionConsumed", retentionMilliseconds=1000))], sessionIdentifier=CONTROL, streamIndex=0, after=1000)
    opened.message(OFFER_WITHOUT_TOTAL, "paused", [send(ACCEPTED), send(pause())], via="again")
    uptime = opened.time + opened.uptime_offset
    opened.step("networkChanged", "paused", [trace("networkChanged")], after=ONE_DAY_MILLISECONDS, uptimeMilliseconds=uptime + ONE_DAY_MILLISECONDS)
    removed = receiver_started("receiver-expiry-with-the-storage-removed", "Storage that was removed (storageUnavailable) leaves no timer but the retention timer: the transfer expires after 15 minutes", record("pauseChanged", pausedBy="receiver", reasons=["storageUnavailable"]))
    run_until_expiry(removed)
    return [closed, opened, removed]


def storage_full():
    builder = ready_with_two_entries("receiver-expiry-with-the-disk-full", "A full disk pauses the transfer and the session is lost: the free-space check runs every 10 seconds while retention time runs, and the transfer expires after 15 minutes")
    builder.step("chunkStarted", "receiving", [plain("setChunkDisposition", sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, disposition="write")], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0)
    builder.step("chunkFailed", "paused", [builder.commit(record("pauseChanged", pausedBy="receiver", reasons=["insufficientStorage"])), send(pause("insufficientStorage")), trace("transferPaused", pausedBy="receiver", reason="insufficientStorage"), start_timer("freeSpaceCheck", CHECK_MILLISECONDS)], sessionIdentifier=CONTROL, entryIndex=0, chunkIndex=0, reason="insufficientStorage", via="insufficientStorage or storageUnavailable")
    committed(builder, builder.commits, "paused")
    lose_the_session(builder)
    run_until_expiry(builder)
    return [builder]


def retention_builders():
    return [*network_loss(), *restart_and_used_up(), *sleep_and_clock_jumps(), *pause_cases(), *storage_full()]
