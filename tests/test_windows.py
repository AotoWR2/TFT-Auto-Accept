import unittest
from unittest.mock import Mock, patch
import windows as win

class MouseTests(unittest.TestCase):
    def run_click(self, wrong_cursor=False, interrupted=False, lose_focus=False, recover=False, identities=None):
        fake = Mock()
        fake.GetForegroundWindow.side_effect = [123,999 if lose_focus else 123,123,123]
        fake.GetAsyncKeyState.return_value = 0
        fake.GetAncestor.return_value = 123
        fake.GetSystemMetrics.side_effect = [-1920,0,4480,1440]
        def cursor(ptr):
            ptr._obj.x,ptr._obj.y = ((0,0) if wrong_cursor and not (recover and fake.SetCursorPos.called) else (-1400,400))
            return 1
        fake.GetCursorPos.side_effect = cursor
        events=[]
        def send(count,ptr,size):
            events.append((ptr._obj.mi.dwFlags,ptr._obj.mi.dx,ptr._obj.mi.dy))
            return 1
        fake.SendInput.side_effect=send
        cancel=Mock()
        cancel.wait.side_effect=[interrupted,False]
        cancel.is_set.return_value=False
        with patch.object(win,'find_window',return_value=123,side_effect=identities),patch.object(win,'user',fake),patch.object(win,'bounds',return_value=(-1900,0,1920,1080)):
            result=win.click(123,(500,400),(-1900,0,1920,1080),cancel)
        return result,events,cancel

    def test_untrusted_or_changed_window(self):
        for handles, sent in [([None], []), ([123, 456], [0xC001])]:
            result, events, _ = self.run_click(identities=handles)
            self.assertFalse(result)
            self.assertEqual([x[0] for x in events], sent)

    def test_move_settle_press_release_negative_monitor(self):
        result,events,cancel=self.run_click()
        self.assertTrue(result)
        self.assertEqual([x[0] for x in events],[0xC001,2,4])
        self.assertEqual(events[0][1],round(520*65535/4479))
        self.assertEqual([x.args[0] for x in cancel.wait.call_args_list],[.055,.035])

    def test_reaim_after_movement(self):
        result,events,_=self.run_click(wrong_cursor=True,recover=True)
        self.assertTrue(result)
        self.assertEqual([x[0] for x in events],[0xC001,2,4])

    def test_background_targets_only_verified_handle(self):
        fake=Mock()
        fake.GetAsyncKeyState.return_value=0
        fake.IsIconic.return_value=False
        stop=Mock()
        stop.wait.return_value=stop.is_set.return_value=False
        rect=(-1920,0,1920,1080)
        with patch.object(win,'user',fake),patch.object(win,'bounds',return_value=rect),patch.object(win,'find_window',return_value=123):
            self.assertTrue(win.window_click(123,(500,400),rect,stop,lambda:True))
            self.assertEqual([call.args for call in fake.PostMessageW.call_args_list],
                             [(123,msg,button,(400<<16)|500) for msg,button in [(512,0),(513,1),(514,0)]])
            fake.PostMessageW.reset_mock()
            self.assertFalse(win.window_click(123,(500,400),rect,stop,lambda:False))
            self.assertEqual(fake.PostMessageW.call_count,1)
            fake.SetCursorPos.assert_not_called()
            fake.SendInput.assert_not_called()

    def test_cursor_miss_never_presses(self):
        result,events,_=self.run_click(wrong_cursor=True)
        self.assertFalse(result)
        self.assertEqual([x[0] for x in events],[0xC001])

    def test_stop_during_movement_never_presses(self):
        result,events,_=self.run_click(interrupted=True)
        self.assertFalse(result)
        self.assertEqual([x[0] for x in events],[0xC001])

    def test_focus_loss_never_presses(self):
        result,events,_=self.run_click(lose_focus=True)
        self.assertFalse(result)
        self.assertEqual([x[0] for x in events],[0xC001])


class CompatibilityTests(unittest.TestCase):
    def test_error87_uses_compatibility_and_releases(self):
        fake=Mock();fake.SendInput.return_value=0
        with patch.object(win,'user',fake),patch.object(win,'INPUT_BACKEND','SendInput'),patch.object(win.C,'get_last_error',return_value=87):
            win.send_mouse(2)
            win.send_mouse(4)
            self.assertEqual(win.INPUT_BACKEND,'Windows compatibility')
            self.assertEqual(fake.SendInput.call_count,1)
            self.assertEqual([x.args[0] for x in fake.mouse_event.call_args_list],[2,4])

    def test_other_errors_do_not_use_fallback(self):
        fake=Mock();fake.SendInput.return_value=0
        with patch.object(win,'user',fake),patch.object(win,'INPUT_BACKEND','SendInput'),patch.object(win.C,'get_last_error',return_value=5):
            with self.assertRaisesRegex(OSError,'button down'):
                win.send_mouse(2)
            fake.mouse_event.assert_not_called()

    def test_compatibility_negative_monitor_movement(self):
        fake=Mock();fake.GetSystemMetrics.side_effect=[-1920,0,4480,1440];fake.SetCursorPos.return_value=1
        with patch.object(win,'user',fake),patch.object(win,'INPUT_BACKEND','Windows compatibility'):
            win.send_mouse(0xC001,round(520*65535/4479),round(400*65535/1439))
            fake.SetCursorPos.assert_called_once_with(-1400,400)

if __name__=='__main__': unittest.main()
