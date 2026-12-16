import unittest
from unittest.mock import patch
import core.window_discovery as window_discovery
from core.window_discovery import owned_windows
class WindowDiscovery(unittest.TestCase):
    def test_only_owned(self):
        def pg(pid):
            if pid==99:raise ProcessLookupError()
            return 8 if pid==42 else 10
        lines='0x001 0 42 host Game native\n0x002 0 43 host Other\n0x003 0 99 host gone\ninvalid\n0x004 0 -1 host bad'
        self.assertEqual(owned_windows(lines,8,pg),[(1,'Game native',42)])
        self.assertEqual(owned_windows(lines,0,pg),[])
    def test_platform_without_process_groups(self):
        with patch.object(window_discovery.os,'getpgid',None,create=True):
            self.assertEqual(owned_windows('0x001 0 42 host Game native',8),[])
