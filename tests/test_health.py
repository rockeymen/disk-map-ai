import os, sys, unittest, subprocess
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import health

class TrashTests(unittest.TestCase):
    @patch('health.os.scandir',side_effect=PermissionError)
    def test_finder(self,scan):
        with patch('health.run',return_value='0|2.0268412928E+10'):
            data=health.mac_trash()
            self.assertEqual(data['trashState'],'verify')
            self.assertIsNone(data['trash'])
            self.assertEqual(data['trashReported'],20268412928)
        with patch('health.run',return_value='2|64000'):
            self.assertEqual(health.mac_trash()['trash'],64000)
        with patch('health.run',side_effect=subprocess.TimeoutExpired('finder',6)):
            self.assertEqual(health.mac_trash()['trashState'],'denied')

    @patch('health.query_bin',side_effect=OSError)
    def test_explorer(self,query):
        for raw,size in [('2|123',123),('1|?',None),('0|0',0),('1|0',0),('invalid',None)]:
            with patch('health.run',return_value=raw):
                self.assertEqual(health.windows_trash('ps')['trash'],size)

    def test_conflicting_count(self):
        with patch('health.query_bin',return_value=health.measurement('windows',0,64000)):
            with patch('health.run',return_value='0|0'):
                self.assertEqual(health.windows_trash('ps')['trashState'],'verify')
            with patch('health.run',return_value='3|58000'):
                self.assertEqual(health.windows_trash('ps')['trash'],58000)

    @unittest.skipUnless(os.name=='nt','Windows Shell')
    def test_windows_native(self):
        self.assertGreaterEqual(health.query_bin()['trashCount'],0)

    @unittest.skipUnless(os.name=='nt','Windows Shell')
    def test_windows_explorer(self):
        with patch('health.query_bin',side_effect=OSError):
            self.assertEqual(health.windows_trash('powershell.exe').get('trashSource'),'explorer')
