"""Voice clean-up: python3 tests/test_voice.py"""
import re, unittest
from pathlib import Path
src = (Path(__file__).parent.parent / "overlay/usr/lib/tessera/agent/voice.py").read_text()
ns = {"re": re}; exec(re.search(r"^def tidy\(.*?(?=^\S)", src, re.S | re.M)[0], ns)


class T(unittest.TestCase):
    def test_tidy(self):
        for a, b in {" Open Firefox.\n": "Open Firefox.", " [BLANK_AUDIO]\n": "", " Thank you.\n": "", " (wind blowing)": "", " *music*": "", " You": "", " - Volume 30%.": "Volume 30%.",
                     " [door] Close this window.": "Close this window.", "Thank you Vortex, open Kate.": "Thank you Vortex, open Kate.", " . . .": "", " OpenKate.": "Open Kate."}.items():
            self.assertEqual(ns["tidy"](a), b, a)


unittest.main()
