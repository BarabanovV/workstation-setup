"""Toggle the default Windows capture endpoint and publish its confirmed state."""
import ctypes
from ctypes import wintypes
import sys
import time

kernel = ctypes.WinDLL("kernel32", use_last_error=True)
kernel.CreateMutexW.restype = wintypes.HANDLE
kernel.CreateSemaphoreW.restype = wintypes.HANDLE
kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel.ReleaseSemaphore.argtypes = [wintypes.HANDLE, wintypes.LONG, ctypes.c_void_p]
press_name = "Local\\PhoneBoxMicPress"


def signal_monitor():
    # The button process only needs Win32 when the resident monitor is running.
    kernel.OpenSemaphoreW.restype = wintypes.HANDLE
    handle = kernel.OpenSemaphoreW(2, False, press_name)
    return handle and kernel.ReleaseSemaphore(handle, 1, None)


if __name__ == "__main__" and sys.argv[1:] == ["mic"] and signal_monitor():
    sys.exit(0)

import json
import os
from pathlib import Path
import uuid
from http.client import HTTPException
from urllib.request import build_opener, ProxyHandler

http = build_opener(ProxyHandler({}))


def request(path, body=None):
    with http.open("http://127.0.0.1:8765/api/" + path, body, timeout=3) as response:
        return response.read()


def guid(value):
    return ctypes.create_string_buffer(uuid.UUID(value).bytes_le)


pointer = ctypes.c_void_p
endpoint_iid = guid("5CDF2C82-841E-4546-9722-0CF74078229A")
meter_iid = guid("C02216F6-8C67-4B5B-9D00-D008E73E0064")
sessions_iid = guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")


def invoke(obj, slot, signature=(), *args):
    table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(pointer)))[0]
    method = ctypes.WINFUNCTYPE(ctypes.c_long, pointer, *signature)(table[slot])
    result = method(obj, *args)
    if result < 0:
        raise OSError("Windows Core Audio error", result)


def activate(device, iid):
    interface = pointer()
    invoke(device, 3, (pointer, wintypes.DWORD, pointer, pointer),
           iid, 23, None, ctypes.byref(interface))
    return interface


def capture_in_use(device):
    manager = activate(device, sessions_iid)
    sessions = pointer()
    try:
        invoke(manager, 5, (pointer,), ctypes.byref(sessions))
        count = ctypes.c_int()
        invoke(sessions, 3, (pointer,), ctypes.byref(count))
        for i in range(count.value):
            session = pointer()
            invoke(sessions, 4, (ctypes.c_int, pointer), i, ctypes.byref(session))
            try:
                state = ctypes.c_int()
                invoke(session, 3, (pointer,), ctypes.byref(state))
                if state.value == 1:  # AudioSessionStateActive
                    return True
            finally:
                invoke(session, 2)
        return False
    finally:
        if sessions:
            invoke(sessions, 2)
        invoke(manager, 2)


class Signal:
    def __init__(self):
        self.zero_since = None
        self.check_at = 0
        self.in_use = False

    def silent(self, device):
        # Meter only. Never start a recording stream or infer mute from an idle input.
        meter = activate(device, meter_iid)
        try:
            peak = ctypes.c_float()
            invoke(meter, 3, (pointer,), ctypes.byref(peak))
        finally:
            invoke(meter, 2)
        if peak.value > 0:
            self.zero_since = None
            return False
        now = time.monotonic()
        self.zero_since = self.zero_since or now
        if now - self.zero_since < .8:
            return False
        if now >= self.check_at:
            self.in_use = capture_in_use(device)
            self.check_at = now + .5
        return self.in_use


def microphone(enumerator, pressed, signal):
    device, volume = pointer(), pointer()
    try:
        # IMMDeviceEnumerator::GetDefaultAudioEndpoint(eCapture, eConsole)
        invoke(enumerator, 4, (ctypes.c_int, ctypes.c_int, pointer), 1, 0, ctypes.byref(device))
        volume = activate(device, endpoint_iid)
        muted = wintypes.BOOL()
        invoke(volume, 15, (pointer,), ctypes.byref(muted))
        if pressed:
            invoke(volume, 14, (wintypes.BOOL, pointer), not muted.value, None)
            invoke(volume, 15, (pointer,), ctypes.byref(muted))
        if muted.value:
            signal.zero_since = None
            return "muted"
        try:
            return "silent" if signal.silent(device) else "live"
        except OSError:
            return "live"
    except OSError:
        return "unavailable"
    finally:
        if volume:
            invoke(volume, 2)
        if device:
            invoke(device, 2)


def output_routes():
    # The audio extension is optional. Do not query playback on a mic-only panel.
    try:
        path = Path(os.environ["LOCALAPPDATA"]) / "WorkstationAudio" / "devices.json"
        devices = json.loads(path.read_text(encoding="utf-8"))
        return {"{0.0.0.00000000}.{" + str(uuid.UUID(devices[role])) + "}": role
                for role in ("headphones", "speakers")}
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        return {}


def playback(enumerator, routes):
    device, name = pointer(), pointer()
    try:
        # Default multimedia rendering endpoint, including changes outside PhoneBox.
        invoke(enumerator, 4, (ctypes.c_int, ctypes.c_int, pointer), 0, 1, ctypes.byref(device))
        invoke(device, 5, (pointer,), ctypes.byref(name))
        return routes.get(ctypes.wstring_at(name).lower(), "other")
    except OSError:
        return "unavailable"
    finally:
        if name:
            ctypes.windll.ole32.CoTaskMemFree(name)
        if device:
            invoke(device, 2)


def publish(status):
    request("push/windows-mic?ttl=90", status.encode("ascii"))


def watch(presses):
    mutex = kernel.CreateMutexW(None, False, "Local\\PhoneBoxDefaultInputStatus")
    if not mutex or ctypes.get_last_error() == 183:
        return
    try:
        from mic_tray import MicTray
        tray = MicTray()
    except (ImportError, OSError):
        tray = None
    ole = ctypes.OleDLL("ole32")
    ole.CoInitialize(None)
    enumerator = pointer()
    try:
        ole.CoCreateInstance(guid("BCDE0395-E52F-467C-8E3D-C4579291692E"), None, 1,
                             guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), ctypes.byref(enumerator))
        monitor(presses, tray, enumerator)
    finally:
        if enumerator:
            invoke(enumerator, 2)
        ole.CoUninitialize()
        if tray:
            tray.close()


def monitor(presses, tray, enumerator):
    signal = Signal()
    last, sent_at, failures = None, 0, 0
    routes = output_routes()
    output, check_at, refresh_at = None, 0, 0
    pressed = False
    while failures < 5:
        try:
            status = microphone(enumerator, pressed, signal)
            if pressed or status != last or time.monotonic() - sent_at >= 20:
                # Confirm the change to the phone before waiting for Explorer.
                try:
                    publish(status)
                finally:
                    if tray:
                        tray.show(status)
                last, sent_at = status, time.monotonic()
                failures = 0
        except (OSError, ValueError, KeyError, HTTPException):
            failures += 1
        now = time.monotonic()
        if routes and now >= check_at:
            check_at = now + .3
            current = playback(enumerator, routes)
            if current != output or now >= refresh_at:
                try:
                    request("push/windows-output?ttl=45", current.encode("ascii"))
                    output, refresh_at = current, now + 15
                except (OSError, HTTPException, ValueError):
                    check_at = now + 2
        if tray:
            tray.pump()
        # Wake immediately on a press. Only this process changes and publishes state.
        pressed = failures < 5 and kernel.WaitForSingleObject(presses, 1000 if failures else 160) == 0


if __name__ == "__main__" and sys.argv[1:] in (["panel-status"], ["mic"]):
    presses = kernel.CreateSemaphoreW(None, 0, 8, press_name)
    if not presses:
        raise ctypes.WinError(ctypes.get_last_error())
    if sys.argv[1] == "mic" and not kernel.ReleaseSemaphore(presses, 1, None):
        raise ctypes.WinError(ctypes.get_last_error())
    watch(presses)
