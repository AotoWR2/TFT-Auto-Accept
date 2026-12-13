import unittest
import numpy as np
from confirmation import accepted_text, unchanged_target


class ConfirmationTests(unittest.TestCase):
    def test_explicit_success_only(self):
        for text in ['Match Found', 'Accept!', 'Match not accepted', 'Waiting for players']:
            self.assertFalse(accepted_text(text))
        for text in ['MATCH ACCEPTED!', 'Spiel angenommen', 'Partie acceptée']:
            self.assertTrue(accepted_text(text))

    def test_changed_target_cancels_press(self):
        before = np.zeros((300,400,3),np.uint8)
        before[140:160,180:220:4] = 255
        profile = before[130:170,140:260]
        self.assertTrue(unchanged_target(before,before.copy(),(200,150),profile,(400,300)))
        self.assertFalse(unchanged_target(before,np.zeros_like(before),(200,150),profile,(400,300)))

