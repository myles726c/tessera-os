"""Mac Link helpers: python3 tests/test_link.py"""
import re, sys, unittest
from pathlib import Path
src = (Path(__file__).parent.parent / "overlay/usr/lib/tessera/link/main.py").read_text()
ns = {}; exec("\n".join(re.findall(r"^def (?:unescape|computers)\(.*?(?=^\S)", src, re.S | re.M)), ns)


class Found(unittest.TestCase):
    def test_macs(self):
        out = ("+;wlan0;IPv4;Sam\\226\\128\\153s\\032MacBook\\032Air;_smb._tcp;local\n"
               "=;wlan0;IPv4;Sam\\226\\128\\153s\\032MacBook\\032Air;_smb._tcp;local;Sams-MacBook-Air.local;192.168.1.9;445;\n"
               "=;wlan0;IPv6;Sam\\226\\128\\153s\\032MacBook\\032Air;_smb._tcp;local;Sams-MacBook-Air.local;fe80::1;445;\n"
               "=;wlan0;IPv4;me;_smb._tcp;local;tessera.local;192.168.1.5;445;\n"
               "=;wlan0;IPv4;odd;_smb._tcp;local;evil.example/../x;192.168.1.6;445;\nbroken;line\n")
        self.assertEqual(ns["computers"](out, "tessera"), [{"host": "Sams-MacBook-Air.local", "name": "Sam’s MacBook Air"}])


unittest.main()
