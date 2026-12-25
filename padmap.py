# padmap.py - make a Qw/ST Pad act like the Tufty's front buttons.
#
# Install: copy this file to the TUFTY drive (next to main.py). qwstpad is
# already built into the firmware. At the top of main.py, add:
#
#     import sys
#     sys.path.append("/system")  # not on the path by default
#     try:
#         import padmap
#         padmap.install()
#     except Exception as e:
#         print("padmap:", e)
#     sys.path.remove("/system")
#
# Every app that uses badge.held/pressed/released/changed then sees pad
# presses as if they were the front buttons. The real buttons keep working.

import time

import _input
from machine import I2C, Pin
from qwstpad import QwSTPad

# Pad key -> badge button.
# LEFT/RIGHT -> A/C follows the Badgeware snake example convention.
MAP = {
    "U": BUTTON_UP,
    "D": BUTTON_DOWN,
    "L": BUTTON_A,
    "R": BUTTON_C,
    "A": BUTTON_A,
    "B": BUTTON_B,
    "X": BUTTON_C,
    "Y": BUTTON_B,
    "+": BUTTON_C,
    # "-" is unused: HOME is a hardware interrupt, not a polled button
}

RETRY_MS = 1000  # how often to look for an unplugged pad

_address = 0x21
_pad = None
_last_try = 0
_now = ()
_prev = ()


def _connect():
    # Creating QwSTPad also configures it, which is needed after every replug
    global _pad, _last_try
    _last_try = time.ticks_ms()
    try:
        _pad = QwSTPad(I2C(0, sda=Pin(4), scl=Pin(5), freq=400_000), _address)
    except Exception:  # no pad there
        _pad = None


def _read_pad():
    global _pad
    if _pad is None:
        if time.ticks_diff(time.ticks_ms(), _last_try) < RETRY_MS:
            return ()
        _connect()
        if _pad is None:
            return ()
    try:
        return [MAP[k] for k, v in _pad.read_buttons().items() if v and k in MAP]
    except OSError:  # unplugged: treat as no buttons, reconnect later
        _pad = None
        return ()


def _poll(self):
    global _now, _prev
    _input.poll()
    _prev = _now
    _now = tuple(set(_input.held) | set(_read_pad()))


def _result(buttons, button):
    return buttons if button is None else button in buttons


def _held(self, button=None):
    return _result(_now, button)


def _pressed(self, button=None):
    return _result(tuple(b for b in _now if b not in _prev), button)


def _released(self, button=None):
    return _result(tuple(b for b in _prev if b not in _now), button)


def _changed(self, button=None):
    return _result(tuple(set(_now) ^ set(_prev)), button)


def install(address=0x21):
    global _address, _now, _prev
    _address = address
    _now = _prev = tuple(_input.held)
    _connect()

    # Patch the firmware's Badge class: run(), badge.update() and all apps go
    # through badge.poll(), so this covers everything.
    cls = type(badge)
    cls.poll = _poll
    cls.held = _held
    cls.pressed = _pressed
    cls.released = _released
    cls.changed = _changed
    print("padmap: Qw/ST Pad", "mapped" if _pad else "not found, will keep looking")
