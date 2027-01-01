import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import surf_alert as s
class TestSurf(unittest.TestCase):
    def test_wrapping_wind(self):
        self.assertTrue(s.in_sector(355,(315,60)))
        self.assertTrue(s.in_sector(30,(315,60)))
        self.assertFalse(s.in_sector(180,(315,60)))
    def test_mid_swell(self):
        self.assertTrue(s.in_sector(250,(235,290)))
        self.assertFalse(s.in_sector(180,(235,290)))
if __name__=='__main__': unittest.main()
