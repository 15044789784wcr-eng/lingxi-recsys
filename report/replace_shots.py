# -*- coding: utf-8 -*-
import io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
from pptx import Presentation
from pptx.util import Inches
from PIL import Image

BASE = r"C:\Users\15044\Documents\deepseek-harness\default-workspace\lingxi-recsys\report"
PPTX = BASE + r"\答辩PPT_必含内容版.pptx"
SHOTS = BASE + r"\shots"

# crop demo.png to 1440x900, focus on the recommendation panels (y=300..1200)
demo = Image.open(SHOTS + r"\demo.png")
print("demo size", demo.size)
demo_c = demo.crop((0, 300, 1440, 1200))
demo_c.save(SHOTS + r"\demo_crop.png")
print("demo_crop", demo_c.size)

# map: picture name -> new image path
mapping = {
    "Picture 8": SHOTS + r"\home.png",
    "Picture 10": SHOTS + r"\demo_crop.png",
    "Picture 12": SHOTS + r"\research.png",
}

prs = Presentation(PPTX)
slide = prs.slides[12]
pics = {}
for sh in list(slide.shapes):
    if "PICTURE" in str(sh.shape_type) and sh.name in mapping:
        pics[sh.name] = (sh.left, sh.top, sh.width, sh.height, sh)

for name, (L, T, Wd, Ht, sh) in pics.items():
    frame = (L, T, Wd, Ht)
    sp = sh._element
    sp.getparent().remove(sp)
    img = mapping[name]
    pic = slide.shapes.add_picture(img, L, T, Wd, Ht)
    print("replaced", name, "->", img, "frame", round(Wd/914400,2), "x", round(Ht/914400,2))

prs.save(PPTX)
print("saved", PPTX)
