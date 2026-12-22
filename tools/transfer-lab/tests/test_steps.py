import threading
import unittest

from lab_observations import Observations
from lab_steps import wait_for_trigger


def acknowledgement(byte_count):
    return {"event": "chunkAcknowledged", "byteCount": byte_count}


class TriggerTest(unittest.TestCase):
    def test_a_progress_trigger_fires_once_enough_bytes_are_acknowledged(self):
        observations = Observations(100)
        recorder = threading.Timer(0.05, lambda: observations.record("sender", acknowledgement(40)))
        recorder.start()

        self.assertTrue(wait_for_trigger({"atProgressPercent": 30}, observations, 5))
        recorder.join()

    def test_a_progress_trigger_gives_up_at_the_timeout(self):
        self.assertFalse(wait_for_trigger({"atProgressPercent": 30}, Observations(100), 0.05))

    def test_a_trace_event_trigger_fires_on_the_named_event(self):
        observations = Observations(100)
        observations.record("receiver", {"event": "transferResumed"})

        trigger = {"onTraceEvent": {"role": "receiver", "event": "transferResumed"}}
        self.assertTrue(wait_for_trigger(trigger, observations, 5))

    def test_a_timed_trigger_is_cancelled_when_the_run_finishes(self):
        observations = Observations(100)
        observations.finish()

        self.assertFalse(wait_for_trigger({"afterSeconds": 60}, observations, 5))
