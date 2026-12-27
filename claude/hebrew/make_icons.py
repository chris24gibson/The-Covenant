# make_icons.py FONT.ttf OUTDIR : Covenant Hebrew's icons, in the Covenant's navy and gold,
# with רות (Ruth) in Noto Serif Hebrew (SIL Open Font License) over a short gold rule.
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
FONT, OUT = sys.argv[1], sys.argv[2]
TOP, BOT = np.array([23.5, 30.5, 38.5]), np.array([29.5, 33.5, 38.5])   # the Covenant icon's navy
GOLD = (198, 181, 148)                                                   # its gold, a touch lighter for the bold letters

def icon(size, text_frac, name, rule=True):
    k = 4; S = size * k
    t = np.linspace(0, 1, S)[:, None, None]
    bg = (TOP * (1 - t) + BOT * t) * np.ones((S, S, 3))
    img = Image.fromarray(bg.astype(np.uint8), 'RGB')
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT, int(S * text_frac), layout_engine=ImageFont.Layout.RAQM)
    word = 'רות'
    l, tp, r, b = d.textbbox((0, 0), word, font=f, direction='rtl', language='he')
    w, h = r - l, b - tp
    y0 = S / 2 - h / 2 - (S * 0.04 if rule else 0)
    d.text((S / 2 - w / 2 - l, y0 - tp), word, font=f, fill=GOLD, direction='rtl', language='he')
    if rule:
        rw, rh = S * 0.16, max(2, S * 0.012)
        ry = y0 + h + S * 0.07
        d.rectangle([S / 2 - rw / 2, ry, S / 2 + rw / 2, ry + rh], fill=GOLD)
    img.resize((size, size), Image.LANCZOS).save(f'{OUT}/{name}', optimize=True)

icon(180, 0.36, 'hebrew-180.png')
icon(192, 0.36, 'hebrew-192.png')
icon(512, 0.36, 'hebrew-512.png')
icon(192, 0.27, 'hebrew-maskable-192.png')
icon(512, 0.27, 'hebrew-maskable-512.png')
icon(32, 0.5, 'hebrew-32.png', rule=False)
icon(16, 0.55, 'hebrew-16.png', rule=False)
