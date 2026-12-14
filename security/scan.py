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


def scan(targets):
    pending = {}
    for path, digest in targets:
        url = request(API + 'files/upload_url')['data']
        time.sleep(16)
        analysis = request(url, path)['data']['id']
        pending[path] = (digest, API + 'analyses/' + quote(analysis, safe=''))
        print(f'Submitted {path.name} {REPORT}{digest}', flush=True)
        time.sleep(16)

    # Share one time budget across both files and stay below four requests per minute.
    deadline = time.monotonic() + 25 * 60
    while pending:
        for path, (digest, url) in list(pending.items()):
            if time.monotonic() >= deadline:
                for remaining, (sha, _) in pending.items():
                    yield remaining, sha, None
                return
            data = request(url)
            status = data['data']['attributes']['status']
            print(f'{path.name} {status}', flush=True)
            if status == 'completed':
                del pending[path]
                yield path, digest, verdict(data, digest)
            if pending:
                time.sleep(20)


def main():
    if not os.getenv('VT_API_KEY'):
        raise SystemExit('Set the VT_API_KEY repository secret before scanning.')
    failed = False
    report = Path('SCAN.md')
    report.write_text('## VirusTotal results at build time\n\nA scan cannot guarantee safety. See the linked reports for current results.\n')
    for path, digest, counts in scan(files(Path('dist'))):
        if counts is None:
            result = 'Timed out before analysis completed'
            failed = True
        else:
            malicious, suspicious, undetected, harmless = counts
            failed |= bool(malicious or suspicious)
            result = (f'{malicious} malicious, {suspicious} suspicious, '
                      f'{undetected} undetected, {harmless} harmless')
        line = f'\n- [{path.name}]({REPORT}{digest}) - {result}. SHA-256 `{digest}`\n'
        print(line, flush=True)
        for out in (report, Path(os.environ['GITHUB_STEP_SUMMARY'])):
            with out.open('a', encoding='utf-8') as f:
                f.write(line)
    if failed:
        raise SystemExit('Detection or incomplete analysis. Review before release.')


if __name__ == '__main__':
    main()
