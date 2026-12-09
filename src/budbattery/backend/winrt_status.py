"""WinRT ``BluetoothDevice.ConnectionStatus`` probe (spike, change 01).

Needs the optional ``spike`` dependency group (``uv sync --group spike``). The WinRT
packages are imported lazily, so this module imports fine without them.
"""

from __future__ import annotations

import asyncio

UNAVAILABLE = "unavailable (install with: uv sync --group spike)"
NOT_FOUND = "not found"
CONNECTED = "connected"
DISCONNECTED = "disconnected"

DEFAULT_TIMEOUT = 5.0


def mac_to_int(mac: str) -> int:
    """``AA:BB:CC:DD:EE:FF`` (or ``-`` separated, or bare hex) to the 48-bit integer WinRT uses."""
    digits = mac.replace(":", "").replace("-", "")
    if len(digits) != 12:
        raise ValueError(f"not a MAC address: {mac!r}")
    return int(digits, 16)


def _load_winrt():
    """Import the WinRT bindings; raises ImportError if the spike group is not installed."""
    from winrt.windows.devices.bluetooth import BluetoothConnectionStatus, BluetoothDevice

    return BluetoothDevice, BluetoothConnectionStatus


async def _lookup(mac: str, device_cls, status_enum) -> str:
    device = await device_cls.from_bluetooth_address_async(mac_to_int(mac))
    if device is None:
        return NOT_FOUND
    try:
        if device.connection_status == status_enum.CONNECTED:
            return CONNECTED
        return DISCONNECTED
    finally:
        close = getattr(device, "close", None)
        if close is not None:
            close()


def _describe(exc: BaseException) -> str:
    """Exception type, HRESULT when the exception carries one, then the (possibly localised)
    message. Callers must match the HRESULT, never the message (ADR 0017)."""
    code = getattr(exc, "winerror", None)
    if not isinstance(code, int) and exc.args and isinstance(exc.args[0], int) and exc.args[0] < 0:
        code = exc.args[0]  # a negative first argument is a failure HRESULT, a positive one errno
    if not isinstance(code, int):
        code = None
    hr = f" 0x{code & 0xFFFFFFFF:08X}" if code is not None else ""
    return f"{type(exc).__name__}{hr}: {exc}"


def connection_status(mac: str, timeout: float = DEFAULT_TIMEOUT) -> str:
    """WinRT connection status for one MAC.

    Returns ``connected``, ``disconnected``, ``not found``,
    ``error: <Type> 0xHRESULT: <message>`` (HRESULT only when known) or the ``UNAVAILABLE``
    text. Never raises. Meant to stop waiting after ``timeout`` seconds; after a timeout the task is
    cancelled and ``asyncio.run`` waits for the cancellation to finish, which a WinRT operation
    that is slow to honour cancel can delay (not verified against real hardware).
    """
    try:
        device_cls, status_enum = _load_winrt()
    except ImportError:
        return UNAVAILABLE
    try:
        return asyncio.run(asyncio.wait_for(_lookup(mac, device_cls, status_enum), timeout=timeout))
    except TimeoutError:
        return "error: timeout"
    except Exception as exc:  # noqa: BLE001 - a probe reports every failure as text
        return f"error: {_describe(exc)}"
