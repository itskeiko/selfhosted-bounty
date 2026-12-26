#!/usr/bin/env python3
"""Remove the footer logo background and set the simple README footer."""
import subprocess, sys
from collections import deque
from pathlib import Path

subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'pillow'], check=True)
from PIL import Image

src = Path('docs/assets/image-5812f47f.png')
if src.exists():
    im = Image.open(src).convert('RGBA')
    w, h = im.size
    px = im.load()
    corners = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
    bg = tuple(sum(c[i] for c in corners) // 4 for i in range(3))
    seen = set()
    q = deque([(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)])
    while q:
        x, y = q.popleft()
        if (x, y) in seen or not (0 <= x < w and 0 <= y < h):
            continue
        r, g, b, a = px[x, y]
        if a > 0 and max(abs(r - bg[0]), abs(g - bg[1]), abs(b - bg[2])) > 36:
            continue
        seen.add((x, y))
        px[x, y] = (r, g, b, 0)
        q.extend([(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)])
    bbox = im.getchannel('A').getbbox()
    if bbox:
        im = im.crop(bbox)
    im.thumbnail((512, 512))
    im.save('docs/assets/footer-logo.png')
    src.unlink()
    print('footer logo', im.size, 'background removed from', bg)

readme_path = Path('README.md')
readme = readme_path.read_text(encoding='utf-8')
footer = ('<img src="docs/assets/footer-logo.png" alt="its-keiko logo" width="96"><br>\n'
          'Spend less time searching, more time hunting your next target.<br>\n'
          '<small>its-keiko</small>')
if 'Made for researchers who read the scope first.' in readme:
    readme = readme.replace('Made for researchers who read the scope first.', footer)
elif 'Spend less time searching' not in readme:
    readme = readme.rstrip() + '\n\n<div align="center">\n' + footer + '\n</div>\n'
readme_path.write_text(readme, encoding='utf-8')
print('footer updated')
