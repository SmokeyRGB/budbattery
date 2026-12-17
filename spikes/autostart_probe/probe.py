"""Spike for change 10 (task 3.2, design D4 and D5): what the startup entry looks like.

Not shipped. Run:

    uv run python spikes/autostart_probe/probe.py             # read only
    uv run python spikes/autostart_probe/probe.py --enable    # writes the Run value
    uv run python spikes/autostart_probe/probe.py --disable   # deletes it and Task Manager's mark

Prints the `budbattery` Run value, `Smart App Control: on/off` (read-only HKLM check), the
StartupApproved bytes in hex and `Autostart.enabled()`.
"""

import argparse

from budbattery.autostart import (
    APPROVED_KEY,
    RUN_KEY,
    VALUE_NAME,
    Autostart,
    WinRegistry,
    current_command,
    smart_app_control_active,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--enable", action="store_true", help="turn Start with Windows on")
    group.add_argument("--disable", action="store_true", help="turn Start with Windows off")
    args = parser.parse_args()

    registry = WinRegistry()
    autostart = Autostart(registry, current_command)
    if args.enable:
        autostart.enable()
    elif args.disable:
        autostart.disable()

    run = registry.read(RUN_KEY, VALUE_NAME)
    approved = registry.read(APPROVED_KEY, VALUE_NAME)
    print(f"Run value: {run[0] if run else 'none'}")
    if approved is None:
        print("Approval bytes: none")
    else:
        value, kind = approved
        text = value.hex(" ") if isinstance(value, bytes) else f"{value!r} (type {kind})"
        print(f"Approval bytes: {text}")
    print(f"Smart App Control: {'on' if smart_app_control_active() else 'off'}")
    print(f"enabled: {autostart.enabled()}")


if __name__ == "__main__":
    main()
