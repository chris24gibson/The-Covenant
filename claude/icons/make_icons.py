# make_icons.py SRC.jpeg OUTDIR : the web reader's icons from Pop's Covenant artwork (gold line art on navy).
# The gold lines are lifted off the photo's background and redrawn on a clean navy, square, so every size
# is opaque (iOS drops or blackens icons with transparency) and centred. Thin lines are thickened a little
# for the small sizes so they still show.
import sys, numpy as np
from PIL import Image, ImageFilter
SRC, OUT = sys.argv[1], sys.argv[2]
im = np.array(Image.open(SRC).convert('RGB')).astype(float)
lum = im.mean(2)
bg_row = np.median(lum, axis=1, keepdims=True)               # the photo's background darkens a touch toward the top
gold = im[lum > 150].mean(0)                                  # the gold of the line art
a = np.clip((lum - bg_row - 6) / (gold.mean() - bg_row - 6), 0, 1)
ys, xs = np.where(a > 0.3)
cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
H = ys.max() - ys.min()
R = np.sqrt((xs - cx) ** 2 + (ys - cy) ** 2).max()           # farthest line from the centre
TOP, BOT = np.array([23.5, 30.5, 38.5]), np.array([29.5, 33.5, 38.5])   # the navy, top and bottom
mask = Image.fromarray((a * 255).astype(np.uint8))

def icon(size, frac_h=None, frac_r=None, stroke=1.6, name=None, top_only=False):
    k = 4                                                     # draw at 4x, then scale down
    S = size * k
    src, ccx, ccy, hh = mask, cx, cy, H
    if top_only:                                              # tab icons: just the cross and star, which still read at 16 px
        y1 = int(ys.min() + 0.42 * H)
        src = mask.crop((0, 0, mask.width, y1)); cy2, cx2 = np.where(a[:y1] > 0.3)
        ccy, ccx = (cy2.min() + cy2.max()) / 2, (cx2.min() + cx2.max()) / 2
        hh = max(cy2.max() - cy2.min(), cx2.max() - cx2.min())
    scale = (frac_h * S / hh) if frac_h else (frac_r * S / R)
    m = src.resize((round(src.width * scale), round(src.height * scale)), Image.LANCZOS)
    want = stroke * k; have = 8 * scale                       # the art's strokes are about 8 px wide
    if want > have:
        r = int(round((want - have) / 2))
        if r >= 1: m = m.filter(ImageFilter.MaxFilter(2 * r + 1))
    canvas = Image.new('L', (S, S), 0)
    canvas.paste(m, (round(S / 2 - ccx * scale), round(S / 2 - ccy * scale)))
    al = np.array(canvas).astype(float)[..., None] / 255
    t = np.linspace(0, 1, S)[:, None, None]
    bg = TOP * (1 - t) + BOT * t
    out = bg * (1 - al) + gold * al
    img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGB').resize((size, size), Image.LANCZOS)
    img.save(f'{OUT}/{name}', optimize=True)
    return img

icon(180, frac_h=0.80, stroke=1.7, name='covenant-180.png')       # apple-touch-icon (iOS rounds the corners itself)
icon(192, frac_h=0.80, stroke=1.7, name='covenant-192.png')
icon(512, frac_h=0.80, stroke=3.0, name='covenant-512.png')
icon(192, frac_r=0.38, stroke=1.6, name='covenant-maskable-192.png')  # whole design inside the 80% safe circle
icon(512, frac_r=0.38, stroke=2.8, name='covenant-maskable-512.png')
f32 = icon(32, frac_h=0.92, stroke=1.5, name='covenant-32.png', top_only=True)
f16 = icon(16, frac_h=0.96, stroke=1.2, name='covenant-16.png', top_only=True)
f48 = icon(48, frac_h=0.90, stroke=1.8, name='covenant-48.png', top_only=True)
f48.save(f'{OUT}/../favicon.ico', sizes=[(16, 16), (32, 32), (48, 48)])
print('gold', gold.round(), 'content h', H, 'radius', round(R))
