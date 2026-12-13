"""Local, optional OCR for a missing success line. Never authorizes a click."""
import re
import cv2


def accepted_text(text):
    words = ' '.join(re.findall(r'[A-ZÉ]+', text.upper()))
    return bool(re.search(r'\b(?:MATCH ACCEPTED|SPIEL ANGENOMMEN|PARTIE ACCEPTÉE|PARTIDA ACEPTADA)\b', words))


def visual_acceptance(frame):
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat
    from winrt.windows.storage.streams import Buffer
    import winrt.windows.foundation.collections
    import winrt.windows.globalization

    h, w = frame.shape[:2]
    region = frame[h//4:4*h//5, w//4:3*w//4]
    gray = cv2.cvtColor(region, cv2.COLOR_RGB2GRAY)
    scale = min(1.0, 1100 / gray.shape[1])
    pixels = cv2.resize(gray, None, fx=scale, fy=scale)
    buf = Buffer(pixels.size)
    buf.length = pixels.size
    memoryview(buf)[:] = pixels.tobytes()
    engine = OcrEngine.try_create_from_user_profile_languages()
    if engine is None:
        raise RuntimeError('No Windows OCR language available')
    with SoftwareBitmap(BitmapPixelFormat.GRAY8, pixels.shape[1], pixels.shape[0]) as bitmap:
        bitmap.copy_from_buffer(buf)
        result = engine.recognize_async(bitmap).get()
        return any(accepted_text(line.text) for line in result.lines)

def unchanged_target(before, after, point, template, original_size):
    """Check that the label at the matched center survived cursor movement."""
    if before.shape != after.shape:
        return False
    h, w = before.shape[:2]
    scale = min(w/original_size[0], h/original_size[1])
    dx = max(8, round(template.shape[1]*scale*.31))
    dy = max(5, round(template.shape[0]*scale*.21))
    x, y = point
    if x < dx or y < dy or x+dx > w or y+dy > h:
        return False
    samples = [cv2.cvtColor(f[y-dy:y+dy,x-dx:x+dx],cv2.COLOR_RGB2GRAY)
               for f in (before,after)]
    return (min(s.std() for s in samples)>9 and
            cv2.matchTemplate(*samples, cv2.TM_CCOEFF_NORMED)[0,0] >= .82)
