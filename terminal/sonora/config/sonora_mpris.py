"""Expose local audio controls without claiming the desktop player's bus name."""
from gi.repository import Gio, GLib

NAME = "org.mpris.MediaPlayer2.AlpacaSonora"
PATH = "/org/mpris/MediaPlayer2"
ROOT = "org.mpris.MediaPlayer2"
PLAYER = ROOT + ".Player"
METHODS = ("Next", "Previous", "Pause", "PlayPause", "Stop", "Play")
STATIC = {
    ROOT: {"Identity": ("s", "Alpaca Sonora"), "DesktopEntry": ("s", "alpacasonora"),
           "CanQuit": ("b", False),
           "CanRaise": ("b", False), "HasTrackList": ("b", False),
           "SupportedUriSchemes": ("as", []), "SupportedMimeTypes": ("as", [])},
    PLAYER: {"CanControl": ("b", True), "CanPlay": ("b", True),
             "CanPause": ("b", True), "CanGoNext": ("b", True),
             "CanGoPrevious": ("b", True), "CanSeek": ("b", False),
             "Rate": ("d", 1.), "MinimumRate": ("d", 1.), "MaximumRate": ("d", 1.)}
}
DYNAMIC = {"Metadata": "a{sv}", "Position": "x", "PlaybackStatus": "s",
           "Shuffle": "b", "LoopStatus": "s"}
WRITABLE = {
    "Shuffle": {True: "ShuffleOn", False: "ShuffleOff"},
    "LoopStatus": {"None": "RepeatOff", "Playlist": "RepeatAll", "Track": "RepeatOne"},
}


def interface(name):
    types = {key: spec[0] for key, spec in STATIC[name].items()}
    xml = f'<node><interface name="{name}">'
    if name == PLAYER:
        types.update(DYNAMIC)
        xml += "".join(f'<method name="{m}"/>' for m in METHODS)
    for key, signature in types.items():
        access = "readwrite" if key in WRITABLE else "read"
        xml += f'<property name="{key}" type="{signature}" access="{access}"/>'
    return Gio.DBusNodeInfo.new_for_xml(xml + "</interface></node>").interfaces[0]


class Controls:
    def __init__(self, bus, player):
        self.bus = bus
        self.player = player
        self.last = {}
        self.objects = []
        self.owner = 0
        try:
            for name in STATIC:
                self.objects.append(bus.register_object(PATH, interface(name), self.call, self.get, self.set))
            self.owner = Gio.bus_own_name_on_connection(
                bus, NAME, Gio.BusNameOwnerFlags.DO_NOT_QUEUE, None, None)
        except GLib.Error:
            self.close()
            raise

    def close(self):
        if self.owner:
            Gio.bus_unown_name(self.owner)
        for registration in self.objects:
            self.bus.unregister_object(registration)

    def call(self, bus, sender, path, interface, method, params, invocation):
        try:
            self.player.control(method)
        except (GLib.Error, RuntimeError, OSError):
            invocation.return_dbus_error("org.freedesktop.DBus.Error.Failed", "Audio lokal tidak tersedia")
            return
        invocation.return_value(None)

    def get(self, bus, sender, path, interface, key):
        if key in STATIC[interface]:
            return GLib.Variant(*STATIC[interface][key])
        return self.variant(key, self.player.snapshot()[key])

    def set(self, bus, sender, path, interface, key, value):
        if interface != PLAYER or key not in WRITABLE or value.get_type_string() != DYNAMIC[key]:
            return False
        command = WRITABLE[key].get(value.unpack())
        if command is None:
            return False
        try:
            self.player.control(command)
        except (GLib.Error, RuntimeError, OSError):
            return False
        return True

    @staticmethod
    def variant(key, value):
        if key == "Metadata":
            types = {"mpris:length": "x", "mpris:trackid": "o", "xesam:artist": "as"}
            value = {k: GLib.Variant(types.get(k, "s"), v) for k, v in value.items()}
        return GLib.Variant(DYNAMIC[key], value)

    def update(self, state):
        changed = {k: self.variant(k, state[k]) for k in ("Metadata", "PlaybackStatus", *WRITABLE)
                   if self.last.get(k) != state[k]}
        if changed:
            self.bus.emit_signal(None, PATH, "org.freedesktop.DBus.Properties", "PropertiesChanged",
                                 GLib.Variant("(sa{sv}as)", (PLAYER, changed, [])))
            self.last = state
