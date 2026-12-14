import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
import cv2
import numpy as np
from core import LogTail, event, locate, POP

class LogTests(unittest.TestCase):
    def test_ready_timer(self):
        from core import ready_seconds
        self.assertEqual(ready_seconds('{"phaseName":"AFK_CHECK","remainingAfkMillis":6500}'),6.5)
        self.assertIsNone(ready_seconds('{"remainingAfkMillis":10000}'))
        self.assertEqual(ready_seconds('AFK_CHECK "remainingAfkMillis":0'),0)

    def test_malformed_timers(self):
        from core import ready_seconds
        for bad in ['9'*5000, '9'*400, '-1', '123.5', '12xyz', '1e10']:
            self.assertIsNone(ready_seconds('AFK_CHECK "remainingAfkMillis":'+bad))

    def test_only_fresh_exact_pop(self):
        now = datetime.now(timezone.utc)
        prefix = now.strftime('[%Y.%m.%d-%H.%M.%S:000]')
        origin = prefix+'[  9]TFT: [Standalone] TFTLobbySubsystem_2147482221: '
        self.assertEqual(event(origin+POP,now),'pop')
        self.assertIsNone(event(prefix+POP,now))
        self.assertIsNone(event(origin+'Chat: '+POP,now))
        self.assertIsNone(event(origin+POP+' extra',now))
        self.assertIsNone(event(origin.replace('LobbySubsystem','PartiesService')+POP,now))
        self.assertEqual(event(origin+'Accepted match',now),'accepted')
        self.assertEqual(event(origin.replace('Standalone','Client')+'Exiting LobbyState[ETFTLobbyState::Matchmaking]',now),'cancel')
        self.assertIsNone(event(prefix+'ReadyCheck: Plugin not ready',now))
        self.assertIsNone(event(origin+POP,now+timedelta(seconds=30)))
        self.assertIsNone(event(POP,now))

    def test_tail_no_replay_partial_rotation_truncate(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'TFT.log'
            path.write_bytes(b'old popup\n')
            tail = LogTail(str(path))
            self.assertEqual(tail.read(),[])
            with path.open('ab') as f: f.write(b'new')
            self.assertEqual(tail.read(),[])
            with path.open('ab') as f: f.write(b' popup\n')
            self.assertEqual(tail.read(),['new popup'])
            path.write_bytes(b'x')
            self.assertEqual(tail.read(),[])
            path.unlink()
            self.assertEqual(tail.read(),[])
            path.write_bytes(b'rotated history\n')
            self.assertEqual(tail.read(),[])

    def test_tail_discards_oversized_records_and_resumes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'TFT.log'
            path.touch()
            tail = LogTail(str(path))
            tail.LIMIT = 16
            tail.read()
            for chunk in (b'a'*16, b'b'*16, b'c'*16):
                with path.open('ab') as f:
                    f.write(chunk)
                self.assertEqual(tail.read(), [])
                self.assertLessEqual(len(tail.partial), tail.LIMIT)
            with path.open('ab') as f:
                f.write(b'fragment\nfresh\n')
            self.assertEqual(tail.read(), ['fresh'])

    def test_tail_rejects_fragments_but_keeps_aligned_records(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'TFT.log'
            path.write_bytes(b'old unfinished')
            tail = LogTail(str(path))
            tail.LIMIT = 8
            tail.read()
            for chunk, expected in [(b'end\nnew\n', ['new']), (b'xxbad\nnew\n', ['new']),
                                    (b'x\nabc\ndef\n', ['abc', 'def']),
                                    (b'12345678', []), (b'9\nok\n', ['ok'])]:
                with path.open('ab') as f:
                    f.write(chunk)
                self.assertEqual(tail.read(), expected)

class VisionTests(unittest.TestCase):
    def setUp(self):
        self.template = np.full((44,160,3),30,np.uint8)
        cv2.rectangle(self.template,(1,1),(158,42),(190,170,110),2)
        cv2.putText(self.template,'ACCEPT',(20,29),cv2.FONT_HERSHEY_SIMPLEX,.65,(240,240,240),2)

    def test_find_moved_and_scaled_button(self):
        for scale in (.75,1,1.25,1.5):
            frame = np.full((round(600*scale),round(1000*scale),3),12,np.uint8)
            patch = cv2.resize(self.template,None,fx=scale,fy=scale)
            h,w = patch.shape[:2]
            frame[200:200+h,300:300+w] = patch
            result = locate(frame,self.template,(1000,600))
            self.assertIsNotNone(result,scale)
            self.assertLess(np.linalg.norm(np.array(result[0])-(300+w/2,200+h/2)),5)

    def test_reject_absent_and_ambiguous(self):
        frame = np.full((600,1000,3),12,np.uint8)
        self.assertIsNone(locate(frame,self.template,(1000,600)))
        frame[100:144,100:260] = self.template
        frame[400:444,700:860] = self.template
        self.assertIsNone(locate(frame,self.template,(1000,600)))

    def test_native_verification_survives_downsampling_phase(self):
        # Thin edges and text at 1440p expose independently resized crop offsets.
        template = cv2.resize(self.template,(291,112),interpolation=cv2.INTER_NEAREST)
        for offset in range(5):
            frame = np.full((1440,2560,3),20,np.uint8)
            x,y = 1100+offset,900+offset
            frame[y:y+112,x:x+291] = template
            match = locate(frame,template,(2560,1440))
            self.assertIsNotNone(match,offset)
            self.assertGreater(match[1],.99)

if __name__=='__main__': unittest.main()
