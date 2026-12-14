import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from PIL import Image
import windows as win
from profile_data import settings, safe_crop, valid_log, safe_error


class ProfileTests(unittest.TestCase):
    def test_bad_settings(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = root/'settings.json'
            for data in [b'{}', b'\xff', b'['*2000, b' '*200000, b'{"size":[false,600]}',
                         b'{"size":[500000,600]}', b'{"log":"relative.log","size":[800,600]}']:
                p.write_bytes(data)
                self.assertEqual(settings(root), {})
            p.write_text(json.dumps(dict(size=[800,600], log=r'D:\TFT.log', extra=1)))
            self.assertEqual(settings(root),dict(size=[800,600], log=r'D:\TFT.log'))

    def test_log_paths(self):
        for path in [None, r'\\server\share\a.log',r'C:\a.txt',r'C:\a.txt:stream.log',
                     r'C:\nul.log',r'C:\a\..\test.log','C:\\path\0.log']:
            self.assertFalse(valid_log(path), path)

    def test_crop_validation(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'accept.png'
            Image.new('RGB',(90,40)).save(p)
            self.assertEqual(safe_crop(p,[800,600]).size,(90,40))
            Image.new('RGB',(500,40)).save(p)
            self.assertIsNone(safe_crop(p,[800,600]))
            Image.new('RGB',(90,40)).save(p,format='JPEG')
            self.assertIsNone(safe_crop(p))
            p.write_bytes(b'broken')
            self.assertIsNone(safe_crop(p))

    def test_diagnostics_do_not_echo_paths(self):
        for error in [ValueError(r'C:\Users\private\test.log'),
                      OSError(5,'Access denied',r'C:\Users\private\test.log'),
                      OSError('Windows failed /private/log')]:
            self.assertNotIn('private',safe_error(error))


class WindowTests(unittest.TestCase):
    def test_identity_verification_required_and_rechecked_after_change(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(win,'_signed_client',return_value=False) as check:
            file = Path(folder)/'TFTClient.exe'
            file.write_bytes(b'fake')
            self.assertFalse(win.trusted_client(str(file)))
            before = check.call_args.args[1]
            file.write_bytes(b'changed')
            self.assertFalse(win.trusted_client(str(file)))
            self.assertNotEqual(before,check.call_args.args[1])

    def test_overlay_blocks_desktop_read_or_discards_result(self):
        rect = (0,0,800,600)
        for clear, count in [([False],0),([True,False],1)]:
            with patch.object(win,'unobstructed',side_effect=clear), \
                    patch.object(win,'visible_at',return_value=True), \
                    patch.object(win,'find_window',return_value=123), \
                    patch.object(win,'client_pixels',return_value=Image.new('RGB',(800,600))) as grab:
                with self.assertRaises(OSError):
                    win._desktop_frame(123,rect)
                self.assertEqual(grab.call_count,count)

    def test_covered_window_uses_only_target_capture(self):
        rect = (0,0,800,600)
        with patch.object(win,'user',Mock()) as api, patch.object(win,'bounds',return_value=rect), \
                patch.object(win,'visible_at',return_value=False), \
                patch.object(win,'find_window',return_value=123), \
                patch.object(win.ImageGrab,'grab',return_value=Image.new('RGB',(800,600))) as grab:
            api.IsIconic.return_value=False
            api.GetForegroundWindow.return_value=123
            self.assertEqual(win.capture(123)[1],rect)
            grab.assert_called_once_with(window=123)


class PayloadTests(unittest.TestCase):
    def test_archive_must_match_installer_payload(self):
        import payload
        import zipfile
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)/'TFTQueue'
            root.mkdir()
            (root/'TFTQueue.exe').write_bytes(b'expected')
            entries = payload.manifest(root)
            path = root.parent/'portable.zip'
            for data in [b'expected', b'unexpected', None]:
                with zipfile.ZipFile(path, 'w') as archive:
                    if data is not None:
                        archive.writestr('TFTQueue/TFTQueue.exe', data)
                if data == b'expected':
                    payload.verify_zip(path, entries)
                else:
                    with self.assertRaises(ValueError):
                        payload.verify_zip(path, entries)
