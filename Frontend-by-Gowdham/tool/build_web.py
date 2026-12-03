"""Release web build for PCs where Windows blocks Flutter's font-subset.exe.

Builds without icon tree shaking, then cuts the Material icon font down to the
icons the app uses. Needs Python with fonttools: pip install fonttools
"""

import re
import subprocess
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "build" / "web"

subprocess.run(
    "flutter build web --no-tree-shake-icons", shell=True, cwd=ROOT, check=True
)

script = (WEB / "main.dart.js").read_text(encoding="utf-8")
# Compiled icons look like: new A.bo(57490,"MaterialIcons",null,!0)
codes = {int(c) for c in re.findall(r'\((\d+),"MaterialIcons"', script)}
if len(codes) < 20 or len(re.findall(r'"MaterialIcons"', script)) != len(
    re.findall(r'\(\d+,"MaterialIcons"', script)
):
    sys.exit("Icon format not recognised; the full icon font was kept.")

path = WEB / "assets" / "fonts" / "MaterialIcons-Regular.otf"
before = path.stat().st_size
font = TTFont(path)
missing = codes - set(font.getBestCmap())
if missing:
    sys.exit(f"Icons missing from the font: {missing}; the full font was kept.")
subsetter = subset.Subsetter()
subsetter.populate(unicodes=codes)
subsetter.subset(font)
font.save(path)
print(f"Icon font: {before // 1024} KB -> {path.stat().st_size // 1024} KB")
