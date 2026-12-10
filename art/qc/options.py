"""Stills of stage two's view (the metal coming, then the shots) at a few settings, side by side, to choose by eye: python3.14 options.py [hold,fov ...]"""
import os, time
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out', 'options'); os.makedirs(OUT, exist_ok=True)
import sys
# Pairs of hold (m) and fov: `options.py 8,56 10,64`; none given, what the game has now.
SETS = [tuple(float(v) for v in a.split(',')) for a in sys.argv[1:]] or [None]
shots = []
with sync_playwright() as p:
    b = p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist', '--mute-audio'])
    for pair in SETS:
        hold, fov = pair or ('now', 'now')
        pg = b.new_context(viewport={'width': 1280, 'height': 720}).new_page()
        pg.add_init_script("document.addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = 'nextjs-portal { display: none !important; }'; document.head.append(s); })")
        pg.goto('http://localhost:3004/?boss=two', wait_until='domcontentloaded'); pg.mouse.move(640, 600)
        pg.wait_for_function('() => window.__fight && window.__fight.STAGES && window.__ride && window.__ride.rhythm', timeout=90000)
        if pair: pg.evaluate(f"() => {{ const F = window.__fight; F.STAGES.two.hold = {hold}; F.STAGES.two.fov = {fov}; }}")
        pg.evaluate("() => { window.__fight.metal.taught = true; window.__ride.rhythm.taught = true; }")
        pg.wait_for_function("() => { const F = window.__fight; return F.fight.mode === 'metal' && F.metal.beads.length > 5 && F.metal.at.on; }", timeout=90000)
        time.sleep(1.2)
        f = os.path.join(OUT, f'hold{hold}-fov{fov}.png'); pg.screenshot(path=f); shots.append((f, f'hold {hold} m, fov {fov}'))
        pg.wait_for_function("() => { const F = window.__fight; return F.fight.mode === 'fire'; }", timeout=60000)
        time.sleep(.55)
        f = os.path.join(OUT, f'hold{hold}-fov{fov}-fire.png'); pg.screenshot(path=f); shots.append((f, f'hold {hold} m, fov {fov}: shots'))
        pg.context.close()
    b.close()
s = Image.new('RGB', (1280 * 2, 720 * len(SETS))); d = ImageDraw.Draw(s)
for i, (f, label) in enumerate(shots):
    x, y = (i % 2) * 1280, (i // 2) * 720
    s.paste(Image.open(f).convert('RGB'), (x, y)); d.rectangle((x, y + 700, x + 260, y + 720), fill=(0, 0, 0)); d.text((x + 6, y + 704), label, fill=(255, 255, 255))
s.save(os.path.join(OUT, 'sheet.png')); print(os.path.join(OUT, 'sheet.png'))
