import ctypes
import subprocess
import time


class FakeInputDriver:
    def __init__(self, tool_path):
        self.tool_path = tool_path

    def run(self, steps):
        result = subprocess.run([self.tool_path] + [str(step) for step in steps], capture_output=True, text=True, timeout=60)
        if result.returncode != 0:
            raise RuntimeError("fake input failed: " + result.stderr)

    def close(self):
        pass


class XTestDriver:
    BUTTONS = {272: 1, 273: 3}

    def __init__(self, display):
        self.x11 = ctypes.CDLL("libX11.so.6")
        self.xtest = ctypes.CDLL("libXtst.so.6")
        self.x11.XOpenDisplay.restype = ctypes.c_void_p
        self.x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        self.display = self.x11.XOpenDisplay(display.encode())
        if not self.display:
            raise RuntimeError("cannot open " + display)

    def run(self, steps):
        index = 0
        display = ctypes.c_void_p(self.display)
        while index < len(steps):
            token = steps[index]
            if token == "move":
                self.xtest.XTestFakeMotionEvent(display, -1, int(steps[index + 1]), int(steps[index + 2]), 0)
                index += 3
            elif token in ("press", "release"):
                self.xtest.XTestFakeButtonEvent(display, self.BUTTONS[int(steps[index + 1])], 1 if token == "press" else 0, 0)
                index += 2
            elif token in ("key-down", "key-up"):
                self.xtest.XTestFakeKeyEvent(display, int(steps[index + 1]) + 8, 1 if token == "key-down" else 0, 0)
                index += 2
            elif token == "sleep":
                self.x11.XFlush(display)
                time.sleep(int(steps[index + 1]) / 1000.0)
                index += 2
            else:
                raise RuntimeError("unknown step " + str(token))
            self.x11.XFlush(display)
        self.x11.XSync(display, 0)

    def close(self):
        self.x11.XCloseDisplay(ctypes.c_void_p(self.display))


class MutterRemoteDesktopDriver:
    def __init__(self, width, height):
        import gi

        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib

        self.glib = GLib
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.width = width
        self.height = height
        self.position = (0, 0)
        reply = self.call("org.gnome.Mutter.RemoteDesktop", "/org/gnome/Mutter/RemoteDesktop", "org.gnome.Mutter.RemoteDesktop", "CreateSession", None)
        self.session_path = reply.unpack()[0]
        self.call("org.gnome.Mutter.RemoteDesktop", self.session_path, "org.gnome.Mutter.RemoteDesktop.Session", "Start", None)
        self.move_relative(-self.width * 2, -self.height * 2)
        self.position = (0, 0)

    def call(self, destination, path, interface, method, parameters):
        from gi.repository import Gio

        return self.bus.call_sync(destination, path, interface, method, parameters, None, Gio.DBusCallFlags.NONE, 10000, None)

    def session_call(self, method, parameters):
        return self.call("org.gnome.Mutter.RemoteDesktop", self.session_path, "org.gnome.Mutter.RemoteDesktop.Session", method, parameters)

    def move_relative(self, delta_x, delta_y):
        self.session_call("NotifyPointerMotionRelative", self.glib.Variant("(dd)", (float(delta_x), float(delta_y))))

    def run(self, steps):
        index = 0
        while index < len(steps):
            token = steps[index]
            if token == "move":
                target_x, target_y = int(steps[index + 1]), int(steps[index + 2])
                self.move_relative(target_x - self.position[0], target_y - self.position[1])
                self.position = (target_x, target_y)
                index += 3
            elif token in ("press", "release"):
                self.session_call("NotifyPointerButton", self.glib.Variant("(ib)", (int(steps[index + 1]), token == "press")))
                index += 2
            elif token in ("key-down", "key-up"):
                self.session_call("NotifyKeyboardKeycode", self.glib.Variant("(ub)", (int(steps[index + 1]), token == "key-down")))
                index += 2
            elif token == "sleep":
                time.sleep(int(steps[index + 1]) / 1000.0)
                index += 2
            else:
                raise RuntimeError("unknown step " + str(token))

    def close(self):
        self.session_call("Stop", None)
