"""Win32 backend via ctypes. Import-safe on non-Windows. Only ShowWindow, BringWindowToTop, SetForegroundWindow. Nothing closed/killed."""
from __future__ import annotations
import sys
from .core import WindowInfo
SW_MINIMIZE = 6
SW_RESTORE = 9
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

class WindowsOnlyError(RuntimeError):
    pass

def is_windows():
    return sys.platform == "win32"

def _user32():
    if not is_windows():
        raise WindowsOnlyError("window control requires Windows")
    import ctypes
    return ctypes.windll.user32

def _process_name(pid):
    import ctypes
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = ctypes.c_ulong(1024)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return buf.value.replace("/", chr(92)).rsplit(chr(92), 1)[-1]
        return ""
    finally:
        kernel32.CloseHandle(handle)

def list_windows():
    user32 = _user32()
    import ctypes
    from ctypes import wintypes
    foreground = user32.GetForegroundWindow()
    found = []
    name_cache = {}
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def callback(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        title_buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, title_buf, length + 1)
        class_buf = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, class_buf, 256)
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value not in name_cache:
            name_cache[pid.value] = _process_name(pid.value)
        if title_buf.value:
            found.append(WindowInfo(hwnd=int(hwnd), title=title_buf.value, process_name=name_cache[pid.value], pid=int(pid.value), visible=True, minimized=bool(user32.IsIconic(hwnd)), is_foreground=(hwnd == foreground), class_name=class_buf.value))
        return True
    user32.EnumWindows(callback, 0)
    return found

def minimize_window(hwnd):
    return bool(_user32().ShowWindow(hwnd, SW_MINIMIZE))

def focus_window(win):
    user32 = _user32()
    if win.minimized:
        user32.ShowWindow(win.hwnd, SW_RESTORE)
    user32.BringWindowToTop(win.hwnd)
    return bool(user32.SetForegroundWindow(win.hwnd))

def notify_beep():
    if is_windows():
        try:
            import ctypes
            ctypes.windll.user32.MessageBeep(0)
        except Exception:
            pass
