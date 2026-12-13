"""Small Win32 boundary: identify TFT, restore its window, capture, guarded mouse input."""
import ctypes as C
import time
from ctypes import wintypes as W
import numpy as np
from PIL import ImageGrab

user = C.WinDLL('user32', use_last_error=True)
kernel = C.WinDLL('kernel32', use_last_error=True)
user.SetProcessDpiAwarenessContext.argtypes = [C.c_void_p]
user.SetProcessDpiAwarenessContext(C.c_void_p(-4))
user.GetForegroundWindow.restype = W.HWND
user.GetAncestor.argtypes = [W.HWND, W.UINT]
user.GetAncestor.restype = W.HWND
user.WindowFromPoint.argtypes = [W.POINT]
user.WindowFromPoint.restype = W.HWND
kernel.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
kernel.OpenProcess.restype = W.HANDLE
kernel.QueryFullProcessImageNameW.argtypes = [W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)]
kernel.CloseHandle.argtypes = [W.HANDLE]
for name in ('IsWindowVisible','IsIconic','SetForegroundWindow'):
    getattr(user,name).argtypes = [W.HWND]
user.ShowWindow.argtypes = [W.HWND,C.c_int]
user.GetClientRect.argtypes = [W.HWND,C.POINTER(W.RECT)]
user.ClientToScreen.argtypes = [W.HWND,C.POINTER(W.POINT)]
user.GetWindowThreadProcessId.argtypes = [W.HWND,C.POINTER(W.DWORD)]

def find_window():
    found = []
    callback = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def visit(hwnd, _):
        if not user.IsWindowVisible(hwnd):
            return True
        pid = W.DWORD()
        user.GetWindowThreadProcessId(hwnd,C.byref(pid))
        handle = kernel.OpenProcess(0x1000,False,pid.value)
        if handle:
            try:
                size = W.DWORD(32768)
                path = C.create_unicode_buffer(size.value)
                if kernel.QueryFullProcessImageNameW(handle,0,path,C.byref(size)):
                    if path.value.lower().split('\\')[-1] in ('tftclient-win64-shipping.exe','tftclient.exe'):
                        rect = bounds(hwnd)
                        if rect[2] > 300 and rect[3] > 200:
                            found.append(hwnd)
            finally:
                kernel.CloseHandle(handle)
        return True
    user.EnumWindows(callback(visit),0)
    # Multiple TFT sessions: fail closed rather than choose an arbitrary target.
    return found[0] if len(found)==1 else None

def bounds(hwnd):
    rect, point = W.RECT(), W.POINT()
    if not user.GetClientRect(hwnd,C.byref(rect)) or not user.ClientToScreen(hwnd,C.byref(point)):
        raise OSError('TFT window disappeared')
    return point.x, point.y, rect.right, rect.bottom

user.ShowWindowAsync.argtypes = [W.HWND,C.c_int]
user.GetWindowRect.argtypes = [W.HWND,C.POINTER(W.RECT)]
user.PostMessageW.argtypes = [W.HWND,W.UINT,W.WPARAM,W.LPARAM]

def restore(hwnd):
    if user.IsIconic(hwnd):
        user.ShowWindowAsync(hwnd,9)
        return False
    if user.GetForegroundWindow()!=hwnd:
        user.SetForegroundWindow(hwnd)
    return user.GetForegroundWindow() == hwnd


def background_capture(hwnd):
    """Use a window-only image, never the desktop of the foreground application."""
    if user.IsIconic(hwnd):
        raise OSError('Waiting for TFT to restore')
    rect = bounds(hwnd)
    x,y,w,h = rect
    outer = W.RECT()
    if not user.GetWindowRect(hwnd,C.byref(outer)):
        raise OSError('TFT window unavailable')
    image = ImageGrab.grab(window=hwnd)
    if image.size != (w,h):
        if image.size != (outer.right-outer.left,outer.bottom-outer.top):
            raise OSError('Cannot map background capture to TFT')
        left,top = x-outer.left,y-outer.top
        image = image.crop((left,top,left+w,top+h))
    if user.IsIconic(hwnd) or bounds(hwnd)!=rect:
        raise OSError('TFT moved during capture')
    return np.array(image),rect


def busy():
    return any(user.GetAsyncKeyState(k)&0x8000 for k in (1,2,4,5,6,16,17,18,0x5B,0x5C))


def window_click(hwnd, point, expected_bounds, cancel, verify):
    """Send client coordinates only to the verified TFT window, without global input."""
    x,y = point
    if not (0<x<min(32768,expected_bounds[2]) and 0<y<min(32768,expected_bounds[3])):
        return False
    packed = (y<<16)|x
    def ready():
        return (not cancel.is_set() and not busy() and not user.IsIconic(hwnd)
                and bounds(hwnd)==expected_bounds and find_window()==hwnd)
    if not ready() or not user.PostMessageW(hwnd,0x200,0,packed):
        return False
    if cancel.wait(.05) or not verify() or not ready():
        return False
    if not user.PostMessageW(hwnd,0x201,1,packed):
        return False
    try:
        cancel.wait(.06)
    finally:
        if not user.PostMessageW(hwnd,0x202,0,packed):
            raise OSError('TFT window did not receive mouse release')
    return True


def visible_at(hwnd, point, rect):
    if user.IsIconic(hwnd) or bounds(hwnd)!=rect:
        return False
    pt = W.POINT(rect[0]+point[0], rect[1]+point[1])
    return user.GetAncestor(user.WindowFromPoint(pt),2)==hwnd


def visible_capture(hwnd):
    # A restored window can be visible while the shell still has keyboard focus.
    rect = bounds(hwnd)
    x,y,w,h = rect
    if not visible_at(hwnd,(w//2,h//2),rect):
        raise OSError('TFT center is covered')
    frame = np.array(ImageGrab.grab(bbox=(x,y,x+w,y+h), all_screens=True))
    if not visible_at(hwnd,(w//2,h//2),rect):
        raise OSError('TFT moved or became covered')
    return frame,rect


def capture(hwnd):
    x,y,w,h = bounds(hwnd)
    if user.GetForegroundWindow()!=hwnd or user.IsIconic(hwnd):
        raise OSError('TFT must be foreground to inspect its button')
    return np.array(ImageGrab.grab(bbox=(x,y,x+w,y+h), all_screens=True)), (x,y,w,h)

class MouseInput(C.Structure):
    _fields_ = [('dx',W.LONG),('dy',W.LONG),('mouseData',W.DWORD),('dwFlags',W.DWORD),('time',W.DWORD),('dwExtraInfo',C.c_size_t)]
class InputUnion(C.Union):
    _fields_ = [('mi',MouseInput)]
class Input(C.Structure):
    _anonymous_ = ('u',)
    _fields_ = [('type',W.DWORD),('u',InputUnion)]
user.SendInput.argtypes = [W.UINT,C.POINTER(Input),C.c_int]
user.GetCursorPos.argtypes = [C.POINTER(W.POINT)]

INPUT_BACKEND = 'SendInput'
user.SendInput.restype = W.UINT
user.mouse_event.argtypes = [W.DWORD,W.DWORD,W.DWORD,W.DWORD,C.c_size_t]
user.mouse_event.restype = None
user.SetCursorPos.argtypes = [C.c_int,C.c_int]

def send_mouse(flags, dx=0, dy=0):
    global INPUT_BACKEND
    stage = {0xC001:'movement',2:'button down',4:'button up'}.get(flags,'input')
    if INPUT_BACKEND == 'SendInput':
        value = Input(type=0,mi=MouseInput(dx=dx,dy=dy,dwFlags=flags))
        C.set_last_error(0)
        sent = user.SendInput(1,C.byref(value),C.sizeof(Input))
        if sent == 1:
            return
        error = C.get_last_error()
        if error != 87:
            raise OSError(f'Windows rejected {stage}: SendInput returned {sent}, error {error}; monitoring stopped')
        # ERROR_INVALID_PARAMETER also reproduced in a plain diagnostic window.
        # Standard compatibility API was verified against that window's button.
        INPUT_BACKEND = 'Windows compatibility'
    if flags == 0xC001:
        vx,vy,vw,vh = [user.GetSystemMetrics(k) for k in (76,77,78,79)]
        x,y = vx+round(dx*(vw-1)/65535), vy+round(dy*(vh-1)/65535)
        C.set_last_error(0)
        if not user.SetCursorPos(x,y):
            raise OSError(f'Windows rejected cursor movement (error {C.get_last_error()})')
    elif flags in (2,4):
        # This API has no success return. Only the game log confirms acceptance.
        user.mouse_event(flags,0,0,0,0)
    else:
        raise ValueError('Unsupported compatibility mouse event')

def click(hwnd, point, expected_bounds, cancel=None, verify=None):
    if user.GetForegroundWindow()!=hwnd or bounds(hwnd)!=expected_bounds:
        return False
    if busy():
        return False
    x,y,w,h = expected_bounds
    px,py = x+point[0],y+point[1]
    if not (x < px < x+w and y < py < y+h):
        return False
    if user.GetAncestor(user.WindowFromPoint(W.POINT(px,py)),2)!=hwnd:
        return False
    # Absolute SendInput movement covers the complete virtual desktop, including
    # monitors with negative origins. Let the game consume movement before press.
    vx,vy,vw,vh = [user.GetSystemMetrics(k) for k in (76,77,78,79)]
    if vw<=1 or vh<=1 or not (vx<=px<vx+vw and vy<=py<vy+vh):
        raise OSError('Target is outside the interactive desktop')
    send_mouse(0xC001,round((px-vx)*65535/(vw-1)),round((py-vy)*65535/(vh-1)))
    if cancel is not None:
        if cancel.wait(.055):
            return False
    else:
        time.sleep(.055)
    if verify is not None and not verify():
        return False
    def guarded():
        return (user.GetForegroundWindow()==hwnd and bounds(hwnd)==expected_bounds
                and user.GetAncestor(user.WindowFromPoint(W.POINT(px,py)),2)==hwnd
                and not busy() and not (cancel is not None and cancel.is_set()))
    if not guarded():
        return False
    cursor = W.POINT()
    def on_target():
        if not user.GetCursorPos(C.byref(cursor)):
            raise OSError('Windows could not read cursor position')
        return abs(cursor.x-px)<=3 and abs(cursor.y-py)<=3
    # Re-aim only after the slow screenshot and final log read have completed.
    if not on_target():
        if not user.SetCursorPos(px,py) or not guarded() or not on_target():
            return False
    send_mouse(2)
    try:
        if cancel is not None:
            cancel.wait(.035)
        else:
            time.sleep(.035)
    finally:
        send_mouse(4)
    return True
