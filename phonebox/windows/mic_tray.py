"""Read-only Windows notification icon for the PhoneBox input monitor."""
import ctypes as c
from ctypes import wintypes as w
from io import BytesIO

from PIL import Image, ImageDraw


class IconData(c.Structure):
    _fields_ = [
        ("cbSize", w.DWORD), ("hWnd", w.HWND), ("uID", w.UINT),
        ("uFlags", w.UINT), ("uCallbackMessage", w.UINT), ("hIcon", w.HICON),
        ("szTip", w.WCHAR * 128),
        ("dwState", w.DWORD), ("dwStateMask", w.DWORD), ("szInfo", w.WCHAR * 256),
        ("uVersion", w.UINT), ("szInfoTitle", w.WCHAR * 64), ("dwInfoFlags", w.DWORD),
        ("guidItem", c.c_byte * 16), ("hBalloonIcon", w.HICON),
    ]


user = c.WinDLL("user32")
user.CreateWindowExW.restype = w.HWND
user.CreateIconFromResourceEx.restype = w.HICON
notify = c.WinDLL("shell32").Shell_NotifyIconW


def make_icon(status):
    color = {"live": "#42df8c", "muted": "#ff535f", "silent": "#ffbe55", "unavailable": "#a0a4ac"}[status]
    image = Image.new("RGBA", (128, 128))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((45, 6, 83, 77), radius=19, fill=color)
    draw.arc((22, 15, 106, 99), 0, 180, fill=color, width=11)
    draw.line((64, 94, 64, 117), fill=color, width=10)
    draw.line((40, 117, 88, 117), fill=color, width=10)
    if status == "muted":
        draw.line((13, 12, 115, 114), fill="#16191d", width=22)
        draw.line((13, 12, 115, 114), fill=color, width=11)
    buf = BytesIO()
    image.resize((32, 32), Image.Resampling.LANCZOS).save(buf, format="PNG")
    data = buf.getvalue()
    return user.CreateIconFromResourceEx(data, len(data), True, 0x30000, 32, 32, 0)


class MicTray:
    def __init__(self):
        self.data = IconData()
        self.data.cbSize = c.sizeof(IconData)
        self.data.hWnd = user.CreateWindowExW(0, "STATIC", "PhoneBox Microphone", 0,
                                               0, 0, 0, 0, None, None, None, None)
        self.data.uID = 1
        self.data.uFlags = 2 | 4  # NIF_ICON | NIF_TIP
        self.icons = {status: make_icon(status) for status in ("live", "muted", "silent", "unavailable")}

    def show(self, status):
        label = {"live": "включён", "muted": "выключен", "silent": "без сигнала", "unavailable": "недоступен"}[status]
        self.data.szTip = "PhoneBox · Микрофон Windows " + label
        self.data.hIcon = self.icons[status]
        if not notify(1, c.byref(self.data)):  # NIM_MODIFY, or add after Explorer restarts
            return bool(notify(0, c.byref(self.data)))
        return True

    def pump(self):
        message = w.MSG()
        while user.PeekMessageW(c.byref(message), None, 0, 0, 1):
            user.DispatchMessageW(c.byref(message))

    def close(self):
        notify(2, c.byref(self.data))
        for icon in self.icons.values():
            user.DestroyIcon(w.HICON(icon))
        user.DestroyWindow(w.HWND(self.data.hWnd))
