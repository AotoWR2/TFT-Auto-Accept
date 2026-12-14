"""Bound and validate local settings and captures before using them."""
from io import BytesIO
import json
from tempfile import NamedTemporaryFile
from pathlib import Path, PureWindowsPath
import re
from PIL import Image


def valid_size(size):
    return (isinstance(size, list) and len(size) == 2 and
            all(type(n) is int and 1 <= n <= 32768 for n in size)
            and size[0] > 300 and size[1] > 200)


def valid_log(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 32767:
        return False
    path = PureWindowsPath(value)
    return (path.is_absolute() and bool(re.fullmatch('[a-zA-Z]:', path.drive))
            and path.suffix.lower() == '.log' and '..' not in path.parts
            and not re.search(r'[\x00-\x1f:*?"<>|]', value[2:])
            and not path.is_reserved())


def bounded(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Expected a local regular file')
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError('File exceeds size limit')
    return data


def settings(folder):
    try:
        raw = json.loads(bounded(folder / 'settings.json', 131072).decode('utf-8-sig'))
    except (ValueError, OSError, RecursionError):
        return {}
    if not isinstance(raw, dict):
        return {}
    result = {}
    if 'log' in raw:
        if not valid_log(raw['log']):
            return {}
        result['log'] = raw['log']
    if valid_size(raw.get('size')):
        result['size'] = raw['size']
    return result


def read_crop(path, size=None):
    data = bounded(Path(path), 16 * 1024 * 1024)
    if not data.startswith(b'\x89PNG\r\n\x1a\n') or data[12:16] != b'IHDR':
        raise ValueError('Expected a PNG capture')
    with Image.open(BytesIO(data), formats=['PNG']) as image:
        w, h = image.size
        if not (25 <= w <= 8192 and 12 <= h <= 4096 and w*h <= 4_194_304):
            raise ValueError('Unexpected crop dimensions')
        if size is not None and (not valid_size(size) or w > size[0]*.6 or h > size[1]*.3):
            raise ValueError('Crop does not match the recorded client size')
        if image.mode != 'RGB' or image.is_animated:
            raise ValueError('Expected a single RGB capture')
        image.load()
        return image.copy()


def safe_crop(path, size=None):
    try:
        return read_crop(path, size)
    except (ValueError, OSError, SyntaxError, Image.DecompressionBombError, OverflowError):
        return None


def safe_error(exc):
    # File system and third-party errors can contain private paths or log data.
    if isinstance(exc, OSError) and exc.filename is None:
        text = str(exc)
        if text.startswith(('TFT ', 'Windows ', 'Target ', 'Cannot map ', 'Waiting for ')) and not re.search(r'[/\\\r\n<>]', text):
            return text[:200]
    return 'Could not complete the operation. Check the local TFT log and saved button.'


def save_bytes(path, data):
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(data)
            stream.close()
            temp.replace(path)
        finally:
            stream.close()
            temp.unlink(missing_ok=True)
