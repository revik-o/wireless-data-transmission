import time


def wait_for_trigger(trigger, observations, timeout_seconds):
    if "atProgressPercent" in trigger:
        percent = trigger["atProgressPercent"]
        return observations.wait_for(lambda current: current.reached_percent(percent), timeout_seconds)
    if "afterSeconds" in trigger:
        return observations.wait_seconds(trigger["afterSeconds"])
    expected = trigger["onTraceEvent"]
    return observations.wait_for(lambda current: current.has_event(expected["role"], expected["event"]), timeout_seconds)


def run_steps(steps, observations, performer, step_log, timeout_seconds):
    for step in steps:
        if not wait_for_trigger(step["trigger"], observations, timeout_seconds):
            return
        performer.perform(step["action"])
        step_log.append({"kind": step["action"]["kind"], "epochMilliseconds": int(time.time() * 1000)})
