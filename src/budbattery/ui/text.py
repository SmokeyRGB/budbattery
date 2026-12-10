"""Text helpers shared by the tray and the popup (change 05, design D1)."""

from __future__ import annotations

import re

_PLACEHOLDER = re.compile(r"%(\d)")


def fill(template: str, *args: str) -> str:
    """Replace `%1`, `%2`, ... in one pass, so an argument is never expanded again."""
    return _PLACEHOLDER.sub(lambda m: args[int(m.group(1)) - 1], template)


def camel(name: str) -> str:
    """`snake_case` to `camelCase`."""
    return re.sub(r"_(\w)", lambda m: m.group(1).upper(), name)
