#!/usr/bin/env python3
import argparse
import sys

import evdev
from evdev import AbsInfo, UInput
from evdev import ecodes as e

STEER_GAIN = 1.0
THRUST_DEADZONE = 0.08
STEER_DEADZONE = 0.05
BRAKE_BELOW = 0.35

BRAKE_BUTTON = e.BTN_TR

PASS_BUTTONS = [
    e.BTN_SOUTH, e.BTN_EAST, e.BTN_NORTH, e.BTN_WEST,
    e.BTN_TL, e.BTN_TR, e.BTN_SELECT, e.BTN_START,
    e.BTN_MODE, e.BTN_THUMBL, e.BTN_THUMBR,
]


def find_device(path):
    """Opens the given input device, or the first Stadia controller it finds. Exits if there is none."""
    if path:
        return evdev.InputDevice(path)
    for p in evdev.list_devices():
        d = evdev.InputDevice(p)
        if "stadia" in d.name.lower():
            return d
    sys.exit("No Stadia-Controller found.")


def make_virtual_pad():
    """Creates a virtual Xbox 360 pad, the controller the emulator expects."""
    stick = AbsInfo(value=0, min=-32768, max=32767, fuzz=16, flat=128, resolution=0)
    trig = AbsInfo(value=0, min=0, max=255, fuzz=0, flat=0, resolution=0)
    hat = AbsInfo(value=0, min=-1, max=1, fuzz=0, flat=0, resolution=0)
    caps = {
        e.EV_KEY: PASS_BUTTONS,
        e.EV_ABS: [
            (e.ABS_X, stick), (e.ABS_Y, stick),
            (e.ABS_RX, stick), (e.ABS_RY, stick),
            (e.ABS_Z, trig), (e.ABS_RZ, trig),
            (e.ABS_HAT0X, hat), (e.ABS_HAT0Y, hat),
        ],
    }
    return UInput(
        caps,
        name="Microsoft X-Box 360 pad",
        vendor=0x045E,
        product=0x028E,
        version=0x110,
        bustype=e.BUS_USB,
    )


def debug(dev):
    """Prints the controller's axes and every button and axis event, to find the right codes."""
    print(dev.path, dev.name)
    for code, info in dev.capabilities().get(e.EV_ABS, []):
        print(e.ABS.get(code, code), info)
    for ev in dev.read_loop():
        if ev.type in (e.EV_KEY, e.EV_ABS):
            print(evdev.categorize(ev), ev.value)


class Hebel:
    def __init__(self, dev, ui):
        self.dev = dev
        self.ui = ui
        abs_caps = dict(dev.capabilities().get(e.EV_ABS, []))
        self.ranges = {code: (info.min, info.max) for code, info in abs_caps.items()}
        self.left_y = e.ABS_Y
        self.right_y = e.ABS_RY if e.ABS_RY in abs_caps else e.ABS_RZ
        self.triggers = {e.ABS_BRAKE: e.ABS_Z, e.ABS_GAS: e.ABS_RZ}
        if self.right_y == e.ABS_RY:
            self.triggers.update({e.ABS_Z: e.ABS_Z, e.ABS_RZ: e.ABS_RZ})
        self.axes = {self.left_y: 0.0, self.right_y: 0.0}
        self.phys_brake = False
        self.auto_brake = None
        self.brake_out = None

    def norm(self, code, value):
        """Scales a raw axis value to -1 (top) to 1 (bottom)."""
        lo, hi = self.ranges.get(code, (-32768, 32767))
        if hi == lo:
            return 0.0
        return (value - lo) / (hi - lo) * 2.0 - 1.0

    @staticmethod
    def thrust(v):
        """Turns a stick position into thrust from 0 to 1: only pushing up counts, with a small deadzone."""
        f = max(0.0, -v)
        if f < THRUST_DEADZONE:
            return 0.0
        return min(1.0, (f - THRUST_DEADZONE) / (1.0 - THRUST_DEADZONE))

    def update_levers(self):
        """Steers with the difference between the two thrust levers, like in the arcade cabinet,
        and brakes automatically when both are pulled back far enough.
        """
        tl = self.thrust(self.axes[self.left_y])
        tr = self.thrust(self.axes[self.right_y])
        steer = max(-1.0, min(1.0, (tl - tr) * STEER_GAIN))
        if abs(steer) < STEER_DEADZONE:
            steer = 0.0
        self.ui.write(e.EV_ABS, e.ABS_X, int(steer * 32767))
        self.auto_brake = (tl + tr) / 2.0 < BRAKE_BELOW
        self.update_brake()

    def update_brake(self):
        """Presses or releases the brake button. It's pressed while the real brake button or the auto brake is on."""
        pressed = self.phys_brake or bool(self.auto_brake)
        if pressed != self.brake_out:
            self.brake_out = pressed
            self.ui.write(e.EV_KEY, BRAKE_BUTTON, 1 if pressed else 0)

    def handle(self, ev):
        """Translates one controller event to the virtual pad: buttons and triggers are passed on,
        the sticks become levers.
        """
        if ev.type == e.EV_KEY and ev.code in PASS_BUTTONS:
            if ev.code == BRAKE_BUTTON:
                self.phys_brake = ev.value != 0
                self.update_brake()
            else:
                self.ui.write(e.EV_KEY, ev.code, 1 if ev.value else 0)
        elif ev.type == e.EV_ABS:
            if ev.code in self.axes:
                self.axes[ev.code] = self.norm(ev.code, ev.value)
                self.update_levers()
            elif ev.code in self.triggers:
                lo, hi = self.ranges.get(ev.code, (0, 255))
                v = 0 if hi == lo else int((ev.value - lo) / (hi - lo) * 255)
                self.ui.write(e.EV_ABS, self.triggers[ev.code], max(0, min(255, v)))
            elif ev.code in (e.ABS_HAT0X, e.ABS_HAT0Y):
                self.ui.write(e.EV_ABS, ev.code, ev.value)
        elif ev.type == e.EV_SYN:
            self.ui.syn()

    def run(self):
        self.update_levers()
        self.ui.syn()
        for ev in self.dev.read_loop():
            self.handle(ev)


def main():
    ap = argparse.ArgumentParser(description="Stadia-Sticks as Podracer-levers")
    ap.add_argument("--device")
    ap.add_argument("--debug", action="store_true")
    args = ap.parse_args()

    dev = find_device(args.device)
    if args.debug:
        debug(dev)
        return

    ui = make_virtual_pad()
    dev.grab()
    print(f"Lever active: {dev.name} -> {ui.name}")
    try:
        Hebel(dev, ui).run()
    except KeyboardInterrupt:
        pass
    finally:
        try:
            dev.ungrab()
        except OSError:
            pass
        ui.close()


if __name__ == "__main__":
    main()
