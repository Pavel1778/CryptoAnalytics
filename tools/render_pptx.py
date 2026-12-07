"""Рендер PPTX в PNG средствами PIL для визуальной проверки слайдов.

Читает реальную геометрию фигур, цвета заливки и текст из presentation.pptx и
рисует приближённое изображение каждого слайда. Нужен только для проверки
вёрстки (наложения, обрезка, контраст), не для показа пользователю.
"""
import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.util import Emu

FONT_DIR = "/usr/share/fonts/truetype/dejavu"
SCALE = 96  # пикселей на дюйм

FONTS = {}


def font(size_pt, bold=False):
    key = (int(size_pt), bold)
    if key not in FONTS:
        name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        FONTS[key] = ImageFont.truetype(str(Path(FONT_DIR) / name), max(6, int(size_pt)))
    return FONTS[key]


def emu_to_px(emu):
    return int(Emu(emu).inches * SCALE)


def rgb(color_format):
    try:
        c = color_format.rgb
        return (c[0], c[1], c[2])
    except Exception:
        return None


def wrap(draw, text, fnt, max_w):
    out = []
    for raw_line in text.split("\n"):
        if not raw_line:
            out.append("")
            continue
        words = raw_line.split(" ")
        line = ""
        for w in words:
            trial = (line + " " + w).strip()
            if draw.textlength(trial, font=fnt) <= max_w:
                line = trial
            else:
                if line:
                    out.append(line)
                line = w
        out.append(line)
    return out


def render_slide(slide, width_px, height_px, bg_color):
    img = Image.new("RGB", (width_px, height_px), bg_color)
    draw = ImageDraw.Draw(img)
    for shape in slide.shapes:
        x, y = emu_to_px(shape.left), emu_to_px(shape.top)
        w, h = emu_to_px(shape.width), emu_to_px(shape.height)
        if shape.shape_type != 13 and not shape.has_text_frame:
            fill = None
            try:
                if shape.fill.type is not None and shape.fill.fore_color:
                    fill = rgb(shape.fill.fore_color)
            except Exception:
                fill = None
            if fill:
                draw.rectangle([x, y, x + w, y + h], fill=fill)
        elif shape.shape_type != 13 and shape.has_text_frame:
            fill = None
            try:
                if shape.fill.type is not None and shape.fill.fore_color:
                    fill = rgb(shape.fill.fore_color)
            except Exception:
                fill = None
            if fill:
                draw.rectangle([x, y, x + w, y + h], fill=fill)
        if shape.shape_type == 13:
            try:
                im = Image.open(io.BytesIO(shape.image.blob)).convert("RGB")
                im = im.resize((max(1, w), max(1, h)))
                img.paste(im, (x, y))
            except Exception:
                draw.rectangle([x, y, x + w, y + h], outline=(200, 80, 80), width=2)
            continue
        if shape.has_text_frame:
            cy = y
            for para in shape.text_frame.paragraphs:
                text = "".join(r.text for r in para.runs) if para.runs else para.text
                if not text:
                    continue
                size_pt = 18
                bold = False
                color = (255, 255, 255)
                if para.runs:
                    size_pt = para.runs[0].font.size.pt if para.runs[0].font.size else 18
                    bold = bool(para.runs[0].font.bold)
                    c = rgb(para.runs[0].font.color) if para.runs[0].font.color else None
                    if c:
                        color = c
                fnt = font(size_pt, bold)
                for ln in wrap(draw, text, fnt, w):
                    draw.text((x, cy), ln, font=fnt, fill=color)
                    cy += int(size_pt * 1.25)
    return img


def main(pptx_path, out_dir):
    prs = Presentation(pptx_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    bg = (30, 36, 43)
    try:
        bg = rgb(prs.slides[0].shapes[0].fill.fore_color) or bg
    except Exception:
        pass
    width_px = emu_to_px(prs.slide_width)
    height_px = emu_to_px(prs.slide_height)
    for i, slide in enumerate(prs.slides, start=1):
        img = render_slide(slide, width_px, height_px, bg)
        path = out / f"slide_{i}.png"
        img.save(path)
        print(f"  {path} ({img.size[0]}x{img.size[1]})")
    print(f"rendered {len(prs.slides)} slides -> {out}")


if __name__ == "__main__":
    pptx = sys.argv[1] if len(sys.argv) > 1 else "results/presentation.pptx"
    outd = sys.argv[2] if len(sys.argv) > 2 else "/tmp/slides"
    main(pptx, outd)
