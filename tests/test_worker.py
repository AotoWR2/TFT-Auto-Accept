"""Exercise the full watcher loop using synthetic logs and mocked Windows input."""
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image
from PySide6.QtCore import QCoreApplication
import app
from core import POP, ACCEPTED

class WorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QCoreApplication.instance() or QCoreApplication([])

    def scenario(self,dry=False,cancel=False,retries=False,displaced=False,screen=False,late=False,delayed=False):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            path = data/'TFT.log'
            path.write_text('old history\n')
            Image.new('RGB',(80,30),'white').save(data/'accept.png')
            worker = app.Worker()
            messages = []
            worker.message.connect(messages.append)
            def pump(seconds):
                until = time.monotonic()+seconds
                while time.monotonic()<until:
                    self.qt.processEvents()
                    time.sleep(.01)
            def append(text):
                stamp = datetime.now(timezone.utc).strftime('[%Y.%m.%d-%H.%M.%S:000]')
                source = 'TFTLobbySubsystem' if text == POP else 'TFTPartiesService'
                stamp += f'[  9]TFT: [Standalone] {source}_2147482221: '
                with path.open('a') as f: f.write(stamp+text+'\n')
            def simulate_click(*args, **kwargs):
                if late:
                    append(ACCEPTED)
                    return kwargs['verify']()
                return not displaced or click.call_count > 1

            def scan(*args, **kwargs):
                if delayed and locator.call_count < 6:
                    return None
                return ((500,300),.99)
            def restore(*args):
                return not delayed or locator.call_count >= 7

            with patch.object(app,'DATA',data), patch.object(app.win,'find_window',return_value=123), \
                 patch.object(app.win,'restore',side_effect=restore), patch.object(app.win.user,'GetForegroundWindow',return_value=99), patch.object(app.win,'visible_at',return_value=True), patch.object(app.win,'visible_capture',return_value=(np.zeros((600,1000,3),np.uint8),(0,0,1000,600))), patch.object(app.win,'window_click',return_value=True) as direct, \
                 patch.object(app.win,'capture',return_value=(np.zeros((600,1000,3),np.uint8),(0,0,1000,600))), \
                 patch.object(app,'locate',side_effect=scan) as locator, \
                 patch.object(app,'visual_acceptance',return_value=screen), patch.object(app,'unchanged_target',return_value=True), patch.object(app.win,'click',side_effect=simulate_click) as click:
                try:
                    worker.start({'log':str(path),'size':[1000,600]},dry=dry)
                    pump(.3)
                    append(POP)
                    if cancel:
                        append('Removed from matchmaking')
                    pump(8.7 if retries else (1.65 if displaced else (2.5 if screen or late else .95)))
                    if delayed:
                        self.assertEqual(direct.call_count,1,messages)
                        self.assertEqual(click.call_count,0)
                        self.assertGreaterEqual(locator.call_count,7)
                        self.assertTrue(any('visible without focus' in msg for msg in messages))
                        return
                    if not retries:
                        self.assertEqual(click.call_count,0 if dry or cancel else (2 if displaced else 1))
                    if screen:
                        self.assertTrue(any('accepted on screen' in s for s in messages), messages)
                    if late:
                        self.assertFalse(any('press/release sent' in s for s in messages))
                        self.assertTrue(any('no click was sent' in s for s in messages),messages)
                    if retries:
                        self.assertGreaterEqual(click.call_count, 5)
                    if displaced:
                        self.assertTrue(any('rechecking before retry' in s for s in messages),messages)
                        self.assertFalse(any('Stopped:' in s for s in messages),messages)
                        self.assertTrue(any('Click 1:' in s for s in messages),messages)
                    if not any((dry,cancel,retries,screen,late)):
                        append(ACCEPTED)
                        pump(.4)
                        self.assertTrue(any('confirmed by TFT' in s for s in messages),messages)
                    pump(.5)
                    if not retries: self.assertLessEqual(click.call_count,2 if displaced else 1)
                finally:
                    worker.stop_event.set()
                    worker.thread.join(3)
                    self.qt.processEvents()
                    self.assertFalse(worker.thread.is_alive())

    def test_delayed_visible_unfocused_popup(self): self.scenario(delayed=True)
    def test_one_click_and_log_confirmation(self): self.scenario()
    def test_visual_confirmation_stops_retries(self): self.scenario(screen=True)
    def test_confirmation_during_hover(self): self.scenario(late=True)
    def test_retry_while_visible(self): self.scenario(retries=True)
    def test_cursor_displacement_retries_without_stopping(self): self.scenario(displaced=True)
    def test_dry_run_never_clicks(self): self.scenario(dry=True)
    def test_cancel_before_detection_never_clicks(self): self.scenario(cancel=True)

if __name__=='__main__': unittest.main()
