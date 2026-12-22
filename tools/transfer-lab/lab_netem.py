from lab_commands import run_checked
from lab_executables import require_executable
from lab_namespaces import ROLES

IMPAIRED_ROLE = "receiver"
NETEM_FIELDS = ("jitterMilliseconds", "lossPercent", "reorderPercent")
REORDER_CORRELATION_PERCENT = 50


class NetemSettingsError(Exception):
    pass


def needs_netem(network_settings):
    return any(network_settings.get(field, 0) > 0 for field in NETEM_FIELDS)


def netem_arguments(network_settings, seed, seeded=True):
    if not needs_netem(network_settings):
        return None
    jitter = network_settings.get("jitterMilliseconds", 0)
    loss = network_settings.get("lossPercent", 0)
    reorder = network_settings.get("reorderPercent", 0)
    if reorder > 0 and jitter == 0:
        raise NetemSettingsError("reorderPercent needs jitterMilliseconds, because netem reorders only delayed packets")
    arguments = []
    if jitter > 0:
        arguments += ["delay", f"{jitter}ms", f"{jitter}ms"]
    if reorder > 0:
        arguments += ["reorder", f"{reorder}%", f"{REORDER_CORRELATION_PERCENT}%"]
    if loss > 0:
        arguments += ["loss", f"{loss}%"]
    return arguments + ["seed", str(seed)] if seeded else arguments


def impair_receiver_path(network, network_settings, seed, seeded=True):
    arguments = netem_arguments(network_settings, seed, seeded)
    if arguments is None:
        return
    tc = require_executable("tc")
    names = ROLES[IMPAIRED_ROLE]
    run_checked([tc, "qdisc", "add", "dev", names["root_link"], "root", "netem", *arguments])
    peer_arguments = netem_arguments(network_settings, seed + 1, seeded)
    run_checked(network.command_in(IMPAIRED_ROLE, [tc, "qdisc", "add", "dev", names["peer_link"], "root", "netem", *peer_arguments]))
