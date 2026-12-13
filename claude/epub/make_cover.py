# make_cover.py ART.jpeg OUTDIR : Kindle eBook covers for The Covenant, Vol. 1 (1600x2560, RGB JPEG, 300 dpi).
# Uses Pop's Covenant artwork (gold line art on navy, claude/icons/covenant-icon-source.jpeg), lifted off its
# background as in claude/icons/make_icons.py. Two choices: navy (the art's own colours) and cream with a navy badge.
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
F = '/mnt/skills/examples/canvas-design/canvas-fonts/'    # Libre Baskerville, Crimson Pro, Arsenal SC (all OFL)
W, H = 1600, 2560
SRC, OUT = sys.argv[1], sys.argv[2]
im = np.array(Image.open(SRC).convert('RGB')).astype(float); lum = im.mean(2)
bg_row = np.median(lum, axis=1, keepdims=True); gold = im[lum > 150].mean(0)
a = np.clip((lum - bg_row - 6) / (gold.mean() - bg_row - 6), 0, 1)
ys, xs = np.where(a > 0.3)
art = Image.fromarray((a * 255).astype(np.uint8)).crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
GOLD = tuple(int(v) for v in gold); NAVY_T, NAVY_B = (23, 30, 38), (30, 34, 39)
CREAM, INK = (245, 238, 224), (28, 34, 44)
def font(n, s): return ImageFont.truetype(F + n, s)
def ctext(d, y, t, f, fill, track=0):
    ws = [d.textlength(c, font=f) for c in t]; tw = sum(ws) + track * (len(t) - 1); x = (W - tw) / 2
    for c, cw in zip(t, ws): d.text((x, y), c, font=f, fill=fill); x += cw + track
def artimg(h):
    w = round(art.width * h / art.height); return art.resize((w, h), Image.LANCZOS)
def navy_bg(w, h):
    t = np.linspace(0, 1, h)[:, None, None]
    g = np.array(NAVY_T) * (1 - t) + np.array(NAVY_B) * t
    return Image.fromarray(np.repeat(g, w, 1).astype(np.uint8), 'RGB')
def words(d, fg, sub):
    ctext(d, 200, 'THE', font('LibreBaskerville-Regular.ttf', 70), fg, track=28)
    ctext(d, 320, 'COVENANT', font('LibreBaskerville-Regular.ttf', 176), fg, track=10)
    d.line([(W / 2 - 170, 590), (W / 2 + 170, 590)], fill=sub, width=4)
    ctext(d, 625, 'The Bible in Narrative Present Tense', font('CrimsonPro-Regular.ttf', 74), fg)
def bottom(d, fg, sub):
    d.line([(W / 2 - 170, 1985), (W / 2 + 170, 1985)], fill=sub, width=4)
    ctext(d, 2025, 'Volume One', font('CrimsonPro-Italic.ttf', 96), fg)
    ctext(d, 2150, 'The Old and New Testaments with Notes', font('CrimsonPro-Regular.ttf', 66), sub)
    ctext(d, 2350, 'CHRISTOPHER GIBSON', font('ArsenalSC-Regular.ttf', 74), fg, track=12)
# 1: navy, the art in gold
c = navy_bg(W, H); d = ImageDraw.Draw(c)
words(d, GOLD, (150, 140, 118))
m = artimg(1060); c.paste(GOLD, ((W - m.width) // 2, 820), m)
bottom(d, GOLD, (190, 180, 155))
c.save(OUT + '/TheCovenant-Vol1-Kindle-cover-navy.jpg', quality=95, dpi=(300, 300))
# 2: cream, the art on a navy badge
c = Image.new('RGB', (W, H), CREAM); d = ImageDraw.Draw(c)
words(d, INK, (150, 128, 90))
S = 1000; bx, by = (W - S) // 2, 860
badge = Image.new('L', (S, S), 0); ImageDraw.Draw(badge).rounded_rectangle([0, 0, S - 1, S - 1], radius=110, fill=255)
c.paste(navy_bg(S, S), (bx, by), badge)
m = artimg(820); c.paste(GOLD, (bx + (S - m.width) // 2, by + (S - m.height) // 2), m)
bottom(d, INK, (110, 90, 60))
d.rectangle([0, 0, W - 1, H - 1], outline=(140, 140, 140), width=4)
c.save(OUT + '/TheCovenant-Vol1-Kindle-cover-cream.jpg', quality=95, dpi=(300, 300))
