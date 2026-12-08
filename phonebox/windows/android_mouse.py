"""Hand the Windows pointer to the configured PhoneBox USB device."""
import ctypes
from ctypes import wintypes
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import time
import tkinter as tk

from android_usb import Transport, SPRITE_HOTSPOT, entry_delta

user = ctypes.WinDLL("user32")
user.GetForegroundWindow.restype = wintypes.HWND
user.IsZoomed.argtypes = [wintypes.HWND]
user.GetPropW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
user.GetPropW.restype = wintypes.HANDLE
user.SetPropW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.HANDLE]
user.RemovePropW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
frame_bounds = ctypes.windll.dwmapi.DwmGetWindowAttribute
frame_bounds.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
DWMWA_EXTENDED_FRAME_BOUNDS = 9
user.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user.SetProcessDPIAware()
user.GetParent.restype = wintypes.HWND
user.FindWindowW.restype = wintypes.HWND
user.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]


def entry_span(width):
    # Marked gap between pinned apps and the notification area at 3840 px / 150%.
    scale = user.GetDpiForSystem() / 144
    return width // 2 + round(548 * scale), width - round(512 * scale)


def maximized_over_edge(window, width, height):
    if not user.IsZoomed(window):
        return False
    outer = wintypes.RECT()
    visible = wintypes.RECT()
    return (user.GetWindowRect(window, ctypes.byref(outer))
            and outer.left <= 0 and outer.top <= 0 and outer.right >= width and outer.bottom >= height
            and frame_bounds(window, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(visible),
                             ctypes.sizeof(visible)) == 0
            and visible.left == visible.top == 0 and visible.right == width
            and visible.bottom == height - 2)


class TaskbarShield:
    """Receive hover on the exposed edge of the auto-hidden primary taskbar."""
    def __init__(self, root):
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        # A fully transparent or click-through window sends hover back to Explorer.
        self.window.attributes("-topmost", True, "-alpha", .015)
        self.window.update_idletasks()
        handle = user.GetParent(self.window.winfo_id())
        user.SetWindowLongW(handle, -20, user.GetWindowLongW(handle, -20) | 0x08000000)
        self.area = None
        self.next_check = 0
        self.marked = set()

    def clear_mark(self, window):
        if user.GetPropW(window, "NonRudeHWND") == 1:
            user.RemovePropW(window, "NonRudeHWND")
        self.marked.discard(window)

    def check_frame(self, w, h):
        # Explorer can mistake a maximized app's invisible resize border for full screen.
        for window in self.marked.copy():
            if not maximized_over_edge(window, w, h):
                self.clear_mark(window)
        window = user.GetForegroundWindow()
        if (window and window not in self.marked and maximized_over_edge(window, w, h)
                and not user.GetPropW(window, "NonRudeHWND")
                and user.SetPropW(window, "NonRudeHWND", 1)):
            self.marked.add(window)

    def hide(self):
        if self.area is not None:
            self.window.withdraw()
            self.area = None

    def update(self, now, w, h, left, right, approaching):
        if now < self.next_check and not approaching:
            return
        # Re-arm on the next idle tick as soon as the taskbar slides out of view.
        self.next_check = now + .1 if self.area else now
        self.check_frame(w, h)
        bar = user.FindWindowW("Shell_TrayWnd", None)
        rect = wintypes.RECT()
        if not (bar and user.GetWindowRect(bar, ctypes.byref(rect))
                and h - 2 <= rect.top < h < rect.bottom
                and 0 <= left < right <= w and desktop_ready(w, h)):
            self.hide()
            self.next_check = now
            return
        area = (left, right, h)
        if self.area != area:
            self.window.geometry(f"{right-left}x2+{left}+{h-2}")
            self.window.deiconify()
            self.area = area
            self.window.lift()
        elif approaching:
            self.window.lift()


class Overlay:
    def __init__(self, root):
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True, "-transparentcolor", "#ff00ff")
        self.canvas = tk.Canvas(self.window, bg="#ff00ff", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.window.update_idletasks()
        handle = user.GetParent(self.window.winfo_id())
        # Layered, click-through and non-activating.
        style = user.GetWindowLongW(handle, -20)
        user.SetWindowLongW(handle, -20, style | 0x80000 | 0x20 | 0x08000000)

    def hide(self):
        self.window.withdraw()


class EntryPreview(Overlay):
    def __init__(self, root):
        super().__init__(root)
        self.geometry = self.marker = None
        self.last_x = None

    def show(self, left, right, height, x):
        geometry = (left, right, height)
        if self.geometry == geometry and x == self.last_x and self.window.winfo_ismapped():
            return
        self.last_x = x
        if self.geometry != geometry:
            self.geometry = geometry
            self.window.geometry(f"{right-left+20}x32+{left-10}+{height-34}")
            self.canvas.delete("all")
            end = right - left + 9
            self.canvas.create_line(10, 21, end, 21, width=5, fill="#122b30")
            self.canvas.create_line(10, 21, end, 21, width=2, fill="#82c9b3")
            for i in range(5):
                tick = 10 + round((end - 10) * i / 4)
                self.canvas.create_line(tick, 15, tick, 27, width=2, fill="#dbfff0")
            self.marker = self.canvas.create_polygon(0, 0, 0, 0, 0, 0, fill="#3ddc84",
                                                     outline="#10251b", width=2)
        p = x - left + 10
        self.canvas.coords(self.marker, p-9, 3, p+9, 3, p, 23)
        self.window.deiconify()
        self.window.lift()


class AndroidIndicator(Overlay):
    def show(self, right, height, active=False):
        scale = user.GetDpiForSystem() / 96
        size = round(36 * scale)
        y = height - round(64 * scale) - size
        self.window.geometry(f"{size}x{size}+{right-size}+{y}")
        canvas = self.canvas
        canvas.delete("all")
        color = "#3ddc84" if active else "#b0b6be"
        for x, tip in ((11, 7), (25, 29)):
            canvas.create_line(x, 15, tip, 8, fill=color, width=2, capstyle=tk.ROUND)
        canvas.create_arc(1, 12, 35, 44, start=0, extent=180, fill=color, outline="")
        for x in (10, 26):
            canvas.create_oval(x-1.5, 20, x+1.5, 23, fill="#10251b", outline="")
        canvas.scale("all", 0, 0, scale, scale)
        self.window.deiconify()
        self.window.lift()

def position():
    point = wintypes.POINT()
    if not user.GetCursorPos(ctypes.byref(point)):
        raise OSError("Desktop unavailable")
    return point.x, point.y


def desktop_ready(width, height):
    window = user.GetForegroundWindow()
    if not window or any(user.GetAsyncKeyState(k) & 0x8000 for k in (1, 2, 4, 5, 6, 27)):
        return False
    rect = wintypes.RECT()
    name = ctypes.create_unicode_buffer(128)
    user.GetClassNameW(window, name, len(name))
    if name.value in ("Progman", "WorkerW", "Shell_TrayWnd"):
        return True
    # Respect Explorer's fullscreen opt-out for borderless desktop windows.
    if user.GetPropW(window, "NonRudeHWND"):
        return True
    # Maximized windows can have invisible resize borders over the auto-hide edge.
    if not user.IsZoomed(window) or frame_bounds(
            window, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect)) != 0:
        if not user.GetWindowRect(window, ctypes.byref(rect)):
            return False
    return not (
        rect.left <= 0 and rect.top <= 0 and rect.right >= width and rect.bottom >= height)


class Mouse:
    def __init__(self):
        self.usb = Transport()
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True, "-alpha", 0.01)
        self.root.configure(bg="black", cursor="none")
        self.root.bind("<Escape>", lambda e: self.leave("escape"))
        self.root.bind("<ButtonPress>", self.button)
        self.root.bind("<ButtonRelease>", self.button)
        self.root.bind("<MouseWheel>", self.wheel)
        self.root.report_callback_exception = self.error
        self.indicator = AndroidIndicator(self.root)
        self.preview = EntryPreview(self.root)
        self.fast_timer = False
        self.shield = TaskbarShield(self.root)
        self.preparing = self.worker.submit(self.usb.connect)
        self.near = False
        self.phase = "idle"
        self.pending = self.hover = None
        self.cooldown = 0
        self.last = time.monotonic()
        self.status("ready")
        self.root.after(20, self.tick)

    def status(self, state):
        self.state = state
        try:
            self.usb.server.with_name("status.txt").write_text(
                datetime.now().isoformat(timespec="seconds") + " " + state, encoding="utf-8")
        except OSError:
            pass

    def error(self, kind, value, trace):
        self.leave(kind.__name__, disconnect=True)

    def leave(self, reason, x=None, disconnect=False):
        self.shield.hide()
        self.indicator.hide()
        self.preview.hide()
        self.near = False
        if self.phase == "active":
            self.root.withdraw()
            user.SetCursorPos(self.entry if x is None else x, self.h - round(user.GetDpiForSystem() * .75))
        self.phase = "closing"
        self.hover = None
        self.cooldown = time.monotonic() + (3 if disconnect else .35)
        if disconnect:
            self.pending = self.worker.submit(self.usb.close)
        else:
            self.pending = self.worker.submit(self.usb.end, leave_edge=reason == "top")
        self.status(reason)

    def button(self, event):
        if self.phase != "active" or event.num not in (1, 2, 3):
            return
        bit = {1: 1, 2: 4, 3: 2}[event.num]
        if event.type == tk.EventType.ButtonPress:
            self.buttons |= bit
        else:
            self.buttons &= ~bit
        self.send()

    def wheel(self, event):
        if self.phase == "active":
            self.send(wheel=max(-127, min(127, round(event.delta / 120))))

    def send(self, dx=0, dy=0, wheel=0):
        self.usb.send(dx, dy, wheel, 0, self.buttons)
        self.last = time.monotonic()

    def idle(self, now):
        if now < self.cooldown:
            return
        if self.preparing and self.preparing.done():
            self.preparing = None
        if not self.preparing and self.usb.channel and now - self.last > 300:
            self.phase = "closing"
            self.pending = self.worker.submit(self.usb.close)
            return
        x, y = position()
        w, h = user.GetSystemMetrics(0), user.GetSystemMetrics(1)
        left, right = entry_span(w)
        in_strip = left <= x < right and h - 90 <= y < h
        self.shield.update(now, w, h, left, right, in_strip and not self.near)
        if not (in_strip and desktop_ready(w, h)):
            if self.near:
                self.preview.hide()
                self.near = False
            self.hover = None
            return
        if (not self.near or (y == h - 1 and self.hover is None)) and not self.preparing:
            self.preparing = self.worker.submit(self.usb.prepare)
        self.near = True
        self.last = now
        # Keep USB preparation early, but show the ruler only close to the edge.
        if y >= h - 24:
            self.preview.show(left, right, h, x)
        elif self.preview.window.winfo_ismapped():
            self.preview.hide()
        if y != h - 1:
            self.hover = None
            return
        self.hover = self.hover or now
        if now - self.hover >= .025:
            self.entry, self.w, self.h = x, w, h
            self.left, self.right = left, right
            self.phase = "starting"
            self.cancelled = False
            self.indicator.show(right, h)
            self.pending = self.worker.submit(self.usb.begin)

    def start(self, now):
        x, y = position()
        if y != self.h - 1 or not self.left <= x < self.right or not desktop_ready(self.w, self.h):
            self.cancelled = True
            self.indicator.hide()
            self.preview.hide()
        elif not self.cancelled:
            self.preview.show(self.left, self.right, self.h, x)
        if not self.pending.done():
            return
        self.width, height = self.pending.result()
        self.pending = None
        self.last = now
        if self.cancelled:
            self.leave("cancelled")
            return
        self.entry = x
        fraction = (x - self.left) / (self.right - self.left - 1)
        self.usb.send(*entry_delta(self.width, height, fraction), 0, 0, 0)
        self.phone_x = fraction * (self.width - 1)
        self.sync_at = None
        self.phase = "active"
        self.started = self.next_check = now
        self.buttons = 0
        self.up = False
        # Keep our input window out of Explorer's full-screen window detection.
        self.root.geometry(f"{self.w}x{self.h - 2}+0+0")
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        user.SetCursorPos(self.w // 2, self.h // 2)
        self.shield.hide()
        self.preview.window.lift()
        self.indicator.show(self.right, self.h, active=True)
        self.status("active")

    def ruler_x(self, phone_x):
        fraction = max(0, min(1, phone_x / (self.width - 1)))
        return self.left + round(fraction * (self.right - self.left - 1))

    def active(self, now):
        if user.GetAsyncKeyState(27) & 0x8000:
            return self.leave("escape")
        if now - self.started > 30 or (self.last == self.started and now - self.started > 2):
            return self.leave("timeout")
        if now - self.started > .2 and self.root.focus_displayof() is None:
            return self.leave("focus")
        if self.usb.process.poll() is not None:
            return self.leave("disconnect", disconnect=True)
        x, y = position()
        dx, dy = x - self.w // 2, y - self.h // 2
        if dx or dy:
            user.SetCursorPos(self.w // 2, self.h // 2)
            self.send(dx, dy)
            if dx:
                # Draw immediately, then correct for Android pointer acceleration at rest.
                self.phone_x = max(0, min(self.width - 1, self.phone_x + dx))
                self.sync_at = now + .1
                self.preview.show(self.left, self.right, self.h, self.ruler_x(self.phone_x))
            if dy:
                self.up = dy < 0
        if self.pending and self.pending.done():
            sample = self.pending
            self.pending = None
            try:
                px, py = sample.result()
            except ValueError:
                if self.check_top:
                    raise
            else:
                if self.check_top and self.up and not self.buttons and py + SPRITE_HOTSPOT <= 12:
                    return self.leave("top", self.ruler_x(px + SPRITE_HOTSPOT))
                if self.sync_at is None:
                    self.phone_x = px + SPRITE_HOTSPOT
                    self.preview.show(self.left, self.right, self.h, self.ruler_x(self.phone_x))
        check_top = self.up and now - self.last < .6
        sync_due = self.sync_at is not None and now >= self.sync_at
        if (check_top or sync_due) and not self.buttons and not self.pending and now >= self.next_check:
            self.check_top = check_top
            if sync_due:
                self.sync_at = None
            self.pending = self.worker.submit(self.usb.pointer)
            self.next_check = now + .035

    def tick(self):
        now = time.monotonic()
        try:
            if self.phase == "idle":
                self.idle(now)
            elif self.phase == "starting":
                self.start(now)
            elif self.phase == "active":
                self.active(now)
            elif self.pending.done():
                self.pending.result()
                self.pending = None
                self.phase = "idle"
        except Exception as exc:
            self.leave(type(exc).__name__, disconnect=True)
        # Use finer timer resolution only while aiming at the phone.
        aiming = self.phase in ("idle", "starting") and self.preview.window.winfo_ismapped()
        if aiming and not self.fast_timer:
            self.fast_timer = ctypes.windll.winmm.timeBeginPeriod(1) == 0
        elif not aiming and self.fast_timer:
            ctypes.windll.winmm.timeEndPeriod(1)
            self.fast_timer = False
        delay = 6 if self.near else 16
        self.root.after(2 if aiming else delay, self.tick)

    def run(self):
        try:
            self.root.mainloop()
        finally:
            if self.fast_timer:
                ctypes.windll.winmm.timeEndPeriod(1)
            for window in self.shield.marked.copy():
                self.shield.clear_mark(window)
            self.worker.shutdown()
            self.usb.close()


if __name__ == "__main__":
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = wintypes.HANDLE
    mutex = kernel.CreateMutexW(None, False, "Local\\PhoneBoxAndroidMouse")
    if mutex and ctypes.get_last_error() != 183:
        Mouse().run()
