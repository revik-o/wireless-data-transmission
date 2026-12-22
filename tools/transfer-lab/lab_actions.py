from lab_storage import TmpfsDestination

NETWORK_ACTIONS = {"linkDown", "linkUp"}
STORAGE_ACTIONS = {"limitFreeSpace", "releaseFreeSpace"}
SUPPORTED_ACTIONS = NETWORK_ACTIONS | STORAGE_ACTIONS


class ActionError(Exception):
    pass


class ActionPerformer:
    def __init__(self, toxiproxy, proxy_name, destination):
        self.toxiproxy = toxiproxy
        self.proxy_name = proxy_name
        self.destination = destination

    def perform(self, action):
        kind = action["kind"]
        if kind in NETWORK_ACTIONS:
            self.toxiproxy.set_enabled(self.proxy_name, kind == "linkUp")
            return
        if not isinstance(self.destination, TmpfsDestination):
            raise ActionError(f"{kind} needs a tmpfs destination")
        if kind == "limitFreeSpace":
            self.destination.limit_free_space(action.get("freeBytes", 0))
        else:
            self.destination.release_free_space()
