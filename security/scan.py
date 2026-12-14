"""Submit only checked release binaries. No runtime dependency in TFT Queue."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import time
from urllib.parse import urlsplit, quote
from urllib.request import build_opener, HTTPRedirectHandler, Request

API = 'https://www.virustotal.com/api/v3/'
REPORT = 'https://www.virustotal.com/gui/file/'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, path=None):
    target = urlsplit(url)
    if target.scheme != 'https' or not (target.hostname or '').endswith('.virustotal.com'):
        raise ValueError('Unexpected VirusTotal host')
    headers = {'x-apikey': os.environ['VT_API_KEY'], 'Accept': 'application/json'}
    body = None
    if path:
        boundary = secrets.token_hex(24)
        headers['Content-Type'] = 'multipart/form-data; boundary=' + boundary
        prefix = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
                  f'filename="{path.name}"\r\nContent-Type: application/octet-stream\r\n\r\n')
        body = prefix.encode() + path.read_bytes() + f'\r\n--{boundary}--\r\n'.encode()
    req = Request(url, data=body, headers=headers)
    with build_opener(NoRedirect).open(req, timeout=240) as response:
        return json.load(response)


def files(folder):
    result = []
    for line in (folder / 'SHA256SUMS.txt').read_text('ascii').splitlines():
        match = re.fullmatch(r'([a-f0-9]{64})  (TFTQueue-Setup-x64\.exe|TFTQueue-\d+(?:\.\d+)+-portable-x64\.zip)', line)
        if not match:
            raise ValueError('Unexpected checksum line')
        digest, name = match.groups()
        path = folder / name
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Invalid release file ' + name)
        result.append((path, digest))
    if len(result) != 2 or {p.suffix for p, _ in result} != {'.exe', '.zip'}:
        raise ValueError('Expected one installer and one portable ZIP')
    return result


def verdict(data, digest):
    if data['meta']['file_info']['sha256'] != digest:
        raise ValueError('VirusTotal returned a different file')
    attr = data['data']['attributes']
    stats = attr['stats']
    counts = [stats[k] for k in ('malicious', 'suspicious', 'undetected', 'harmless')]
    if attr['status'] != 'completed' or any(type(n) != int or n < 0 for n in counts) or not sum(counts):
        raise ValueError('No completed analysis with usable verdicts')
    return counts


def scan(path, digest):
    url = request(API + 'files/upload_url')['data']
    time.sleep(16)
    analysis = request(url, path)['data']['id']
    print(f'{path.name} {REPORT}{digest}', flush=True)
    for _ in range(25):
        time.sleep(25)
        data = request(API + 'analyses/' + quote(analysis, safe=''))
        if data['data']['attributes']['status'] == 'completed':
            return verdict(data, digest)
    raise TimeoutError('No completed report')


def main():
    if not os.getenv('VT_API_KEY'):
        raise SystemExit('Set the VT_API_KEY repository secret before scanning.')
    failed = False
    report = Path('SCAN.md')
    report.write_text('## VirusTotal results at build time\n\nA scan cannot guarantee safety. See the linked reports for current results.\n')
    for path, digest in files(Path('dist')):
        malicious, suspicious, undetected, harmless = scan(path, digest)
        line = (f'\n- [{path.name}]({REPORT}{digest}) — {malicious} malicious, '
                f'{suspicious} suspicious, {undetected} undetected, {harmless} harmless. '
                f'SHA-256 `{digest}`\n')
        print(line, flush=True)
        for out in (report, Path(os.environ['GITHUB_STEP_SUMMARY'])):
            with out.open('a', encoding='utf-8') as f:
                f.write(line)
        failed |= bool(malicious or suspicious)
        time.sleep(16)
    if failed:
        raise SystemExit('Detection reported. Review before release.')


if __name__ == '__main__':
    main()
