import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from security import scan


class ReleaseTests(unittest.TestCase):
    def test_manifest(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            lines = []
            for name in ['TFTQueue-Setup-x64.exe', 'TFTQueue-1.0-portable-x64.zip']:
                data = name.encode()
                (folder / name).write_bytes(data)
                lines.append(hashlib.sha256(data).hexdigest() + '  ' + name)
            manifest = folder / 'SHA256SUMS.txt'
            manifest.write_text('\n'.join(lines))
            self.assertEqual(len(scan.files(folder)), 2)
            (folder / name).write_bytes(b'changed')
            with self.assertRaises(ValueError):
                scan.files(folder)
            for bad in [lines[:1], [lines[0]] * 2, [lines[0].replace('TFTQueue', '../TFTQueue')]]:
                manifest.write_text('\n'.join(bad))
                with self.assertRaises(ValueError):
                    scan.files(folder)

    def test_untrusted_upload_host(self):
        for url in ['http://www.virustotal.com', 'https://fakevirustotal.com', 'https://www.virustotal.com.example.org']:
            with self.assertRaises(ValueError):
                scan.request(url)

    def test_results_must_match(self):
        attr = dict(status='completed', stats=dict(malicious=0, suspicious=0, undetected=53, harmless=0))
        data = dict(meta=dict(file_info=dict(sha256='abc')), data=dict(attributes=attr))
        self.assertEqual(scan.verdict(data, 'abc'), [0, 0, 53, 0])
        with self.assertRaises(ValueError):
            scan.verdict(data, 'other')
        attr['status'] = 'queued'
        with self.assertRaises(ValueError):
            scan.verdict(data, 'abc')
        attr['status'] = 'completed'
        attr['stats']['undetected'] = 0
        with self.assertRaises(ValueError):
            scan.verdict(data, 'abc')

    def test_release_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / 'report'
            with patch.dict(scan.os.environ, VT_API_KEY='mock', GITHUB_STEP_SUMMARY=str(report)), \
                    patch.object(scan, 'files', return_value=[(report, 'digest')]), \
                    patch.object(scan, 'Path', return_value=report), patch.object(scan.time, 'sleep'), \
                    patch.object(scan, 'scan') as check, patch('builtins.print'):
                for stats in [[0, 1, 50, 0], [1, 0, 50, 0]]:
                    check.return_value = stats
                    with self.assertRaises(SystemExit):
                        scan.main()
                check.return_value = [0, 0, 50, 0]
                scan.main()
                check.side_effect = TimeoutError()
                with self.assertRaises(TimeoutError):
                    scan.main()
