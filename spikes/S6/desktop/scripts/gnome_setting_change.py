import json
import subprocess
import sys
import time

import os

log_path = sys.argv[1]
private_configuration = os.environ.get("XDG_CONFIG_HOME", "")
dconf_process = os.environ.get("S6_PRIVATE_DCONF_PROCESS", "")
with open("/proc/%s/environ" % dconf_process, "rb") as handle:
    dconf_environment = handle.read().split(b"\0")
if not private_configuration.startswith("/tmp/") or ("XDG_CONFIG_HOME=" + private_configuration).encode() not in dconf_environment:
    print("refusing to write settings: the dconf service is not the private one", flush=True)
    sys.exit(4)


def events():
    with open(log_path) as handle:
        return [json.loads(line) for line in handle if line.strip()]


def layouts():
    return [event for event in events() if event["kind"] == "layout"]


def change(key, value):
    subprocess.run(["gsettings", "set", "org.gnome.desktop.wm.preferences", key, value], check=True, timeout=20)


time.sleep(4)
print("startup layout", json.dumps(layouts()[-1]["detail"]["resolved"]), json.dumps(layouts()[-1]["detail"]["doubleClickAction"]), flush=True)
change("button-layout", "close,minimize:maximize")
time.sleep(2)
print("after button-layout change", json.dumps(layouts()[-1]["detail"]["resolved"]["layout"]), flush=True)
change("action-double-click-titlebar", "minimize")
time.sleep(2)
print("after double-click change", json.dumps(layouts()[-1]["detail"]["doubleClickAction"]), flush=True)

