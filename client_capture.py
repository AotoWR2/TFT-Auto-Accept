"""Copy only the visible client rectangle. No full-desktop intermediate image."""
import ctypes as C
from ctypes import wintypes as W
import numpy as np

gdi = C.WinDLL('gdi32', use_last_error=True)
user = C.WinDLL('user32', use_last_error=True)
user.GetDC.argtypes = [W.HWND]
user.GetDC.restype = W.HDC
user.ReleaseDC.argtypes = [W.HWND, W.HDC]
gdi.CreateCompatibleDC.argtypes = [W.HDC]
gdi.CreateCompatibleDC.restype = W.HDC
gdi.CreateDIBSection.argtypes = [W.HDC, C.c_void_p, W.UINT, C.POINTER(C.c_void_p), W.HANDLE, W.DWORD]
gdi.CreateDIBSection.restype = W.HANDLE
gdi.SelectObject.argtypes = [W.HDC, W.HANDLE]
gdi.SelectObject.restype = W.HANDLE
gdi.BitBlt.argtypes = [W.HDC, C.c_int, C.c_int, C.c_int, C.c_int, W.HDC, C.c_int, C.c_int, W.DWORD]
gdi.DeleteObject.argtypes = [W.HANDLE]
gdi.DeleteDC.argtypes = [W.HDC]


def client_pixels(hwnd, width, height):
    if not hwnd or min(width,height) <= 0 or width * height > 40_000_000:
        raise OSError('TFT capture size unavailable')
    source = user.GetDC(hwnd)
    if not source:
        raise OSError('TFT client unavailable')
    memory = bitmap = old = None
    try:
        # BITMAPINFOHEADER with a negative height for top-down BGRA rows.
        header = (W.DWORD * 10)(40, width, -height, (32 << 16) | 1)
        bits = C.c_void_p()
        memory = gdi.CreateCompatibleDC(source)
        if not memory:
            raise OSError('Windows capture buffer unavailable')
        bitmap = gdi.CreateDIBSection(source, header, 0, C.byref(bits), None, 0)
        if not bitmap or not bits.value:
            raise OSError('Windows capture bitmap unavailable')
        old = gdi.SelectObject(memory, bitmap)
        if not old or not gdi.BitBlt(memory, 0, 0, width, height, source, 0, 0, 0x00CC0020):
            raise OSError('TFT client capture failed')
        if not gdi.GdiFlush():
            raise OSError('TFT client capture incomplete')
        buffer = (C.c_ubyte * (width*height*4)).from_address(bits.value)
        return np.frombuffer(buffer, dtype=np.uint8).reshape(height,width,4)[:,:,2::-1].copy()
    finally:
        if old:
            gdi.SelectObject(memory, old)
        if bitmap:
            gdi.DeleteObject(bitmap)
        if memory:
            gdi.DeleteDC(memory)
        user.ReleaseDC(hwnd, source)
