"""Log-only event detection and scale-aware visual matching. No Riot API calls."""
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import re
import cv2
import numpy as np

POP = 'Match found, showing AFK Check Modal'
ACCEPTED = 'Match accepted successfully'
STAMP = re.compile(r'^\[(\d{4}\.\d{2}\.\d{2}-\d{2}\.\d{2}\.\d{2}:\d{3})\]')

def age_seconds(line: str, now: datetime | None = None):
    stamp = STAMP.match(line)
    if not stamp:
        return float('inf')
    try:
        at = datetime.strptime(stamp[1], '%Y.%m.%d-%H.%M.%S:%f').replace(tzinfo=timezone.utc)
    except ValueError:
        return float('inf')
    return ((now or datetime.now(timezone.utc)) - at).total_seconds()

RECORD = re.compile(
    r'\[\s*[0-9]{1,10}\]TFT: \[(Standalone|Client)\] '
    r'(TFTLobbySubsystem|TFTPartiesService)_[0-9]{1,20}: ([^\r\n]+)'
)

def event(line: str, now: datetime | None = None) -> str | None:
    if len(line) > 4096:
        return None
    stamp = STAMP.match(line)
    record = stamp and RECORD.fullmatch(line.rstrip(), stamp.end())
    if not record or not -2 <= age_seconds(line,now) <= 10:
        return None
    client, source, message = record.groups()
    lobby = source == 'TFTLobbySubsystem'
    if client == 'Standalone' and lobby and message == POP:
        return 'pop'
    if message == ('Accepted match' if lobby else ACCEPTED):
        return 'accepted'
    if message.startswith(('Exiting LobbyState[ETFTLobbyState::Matchmaking]',
                           'Matchmaking Update[MATCHMAKING]', 'Removed from matchmaking')):
        return 'cancel'
    return None

class LogTail:
    """Follow append-only bytes; never replay pre-existing content on attachment/rotation."""
    LIMIT = 1024 * 1024

    def __init__(self, path: str):
        self.path = Path(path)
        self.identity = None
        self.offset = 0
        self.partial = b''
        self.discard = False

    def read(self) -> list[str]:
        try:
            with self.path.open('rb') as f:
                import os
                st = os.fstat(f.fileno())
                identity = (st.st_dev, st.st_ino)
                if identity != self.identity or st.st_size < self.offset:
                    self.identity, self.offset, self.partial = identity, st.st_size, b''
                    self.discard = False
                    if self.offset:
                        f.seek(self.offset - 1)
                        self.discard = f.read(1) != b'\n'
                    return []
                if st.st_size == self.offset:
                    return []
                # A burst can leave the read boundary in the middle of a record.
                if st.st_size - self.offset > self.LIMIT:
                    self.offset, self.partial = st.st_size - self.LIMIT, b''
                    f.seek(self.offset - 1)
                    self.discard = f.read(1) != b'\n'
                f.seek(self.offset)
                chunk = f.read(self.LIMIT)
                self.offset = f.tell()
                if self.discard:
                    _, newline, chunk = chunk.partition(b'\n')
                    if not newline:
                        return []
                    self.discard = False
                lines = (self.partial + chunk).split(b'\n')
                self.partial = lines.pop()
                if len(self.partial) > self.LIMIT:
                    self.partial = b''
                    self.discard = True
                return [line.decode('utf-8', errors='replace') for line in lines
                        if len(line) <= self.LIMIT]
        except FileNotFoundError:
            self.identity, self.offset, self.partial, self.discard = None, 0, b'', False
            return []

def locate(frame: np.ndarray, template: np.ndarray, original_size: tuple[int, int], *, fast=False):
    """Return center, confidence. Reject weak and spatially ambiguous candidates."""
    h, w = frame.shape[:2]
    factor = min(1.0, 1000 / w)
    full_gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
    gray = cv2.resize(full_gray, None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA)
    source = cv2.cvtColor(template, cv2.COLOR_RGB2GRAY)
    base = min(w / original_size[0], h / original_size[1]) * factor
    candidates = []
    scales = np.array([1.0]) if fast else np.unique(np.append(np.linspace(.65, 1.4, 25), 1.0))
    for scale in base * scales:
        tw, th = round(source.shape[1] * scale), round(source.shape[0] * scale)
        if tw < 12 or th < 8 or tw >= gray.shape[1] or th >= gray.shape[0]:
            continue
        needle = cv2.resize(source, (tw, th), interpolation=cv2.INTER_AREA)
        if needle.std() < 12:
            continue
        result = cv2.matchTemplate(gray, needle, cv2.TM_CCOEFF_NORMED)
        _, score, _, pos = cv2.minMaxLoc(result)
        x, y = pos
        candidates.append((score, x / factor, y / factor, scale / factor))
        # A second similarly good button elsewhere is not a safe click target.
        result[max(0,y-th//2):y+th//2+1, max(0,x-tw//2):x+tw//2+1] = -1
        _, second, _, p2 = cv2.minMaxLoc(result)
        candidates.append((second, p2[0]/factor, p2[1]/factor, scale/factor))
    if not candidates:
        return None
    # Coarse resampling has a phase offset relative to an independently resized
    # crop. Verify at native pixels so a 1-2 px translation cannot spoil a match.
    refined = []
    for coarse, x, y, scale in candidates:
        if coarse < .55:
            continue
        tw, th = round(source.shape[1]*scale), round(source.shape[0]*scale)
        margin = max(4, round(5/factor))
        left, top = max(0,round(x)-margin), max(0,round(y)-margin)
        right, bottom = min(w,round(x)+tw+margin), min(h,round(y)+th+margin)
        if right-left < tw or bottom-top < th:
            continue
        needle = cv2.resize(source,(tw,th),interpolation=cv2.INTER_AREA)
        result = cv2.matchTemplate(full_gray[top:bottom,left:right],needle,cv2.TM_CCOEFF_NORMED)
        _,score,_,pos = cv2.minMaxLoc(result)
        refined.append((score,left+pos[0]+tw/2,top+pos[1]+th/2))
    candidates = sorted(refined,reverse=True)
    if not candidates:
        return None
    best = candidates[0]
    if best[0] < .90:
        return None
    for other in candidates[1:]:
        if np.hypot(other[1]-best[1], other[2]-best[2]) > max(20, template.shape[0]*base/factor):
            if other[0] > best[0] - .06:
                return None
    return (round(best[1]), round(best[2])), float(best[0])

def ready_seconds(line):
    """Use only the current ready check's remaining time, never extend the deadline."""
    if 'AFK_CHECK' not in line or 'remainingAfkMillis' not in line:
        return None
    match = re.search(r'"remainingAfkMillis"\s*:\s*([0-9]{1,9})(?=\s*(?:[,}]|$))', line.replace(chr(92), ''))
    if not match:
        return None
    return min(10.0, int(match[1])/1000)
