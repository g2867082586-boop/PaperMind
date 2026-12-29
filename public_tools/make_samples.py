"""Generate original, printable Chinese math samples and pixel-space annotations.

Usage: python public_tools/make_samples.py OUTPUT_DIRECTORY
Requires Pillow and an installed CJK font. To use another font set
PAPERMIND_FONT to its file path. For byte-identical JPEGs use the same
font files, Pillow and JPEG codec as the first run.
"""

import argparse
from functools import lru_cache
import json
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1500, 2120
INK, SOFT, GREEN = "#161f28", "#5d6c73", "#15584e"
RULE = "#b7c7c5"


@lru_cache(maxsize=None)
def font(size, bold=False):
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    paths = [
        os.environ.get("PAPERMIND_FONT"),
        fonts / ("msyhbd.ttc" if bold else "simsun.ttc"),
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        fonts / "msyh.ttc",
    ]
    for path in paths:
        if path and Path(path).is_file():
            # The Noto collection's third face uses simplified Chinese.
            index = 2 if Path(path).name == "NotoSansCJK-Regular.ttc" else 0
            return ImageFont.truetype(str(path), size, index=index)
    raise SystemExit("Install a Chinese font or set PAPERMIND_FONT to its path.")


class Page:
    def __init__(self, number, title):
        self.number = number
        self.title = title
        self.truth = []
        self.img = Image.new("RGB", (W, H), "white")
        self.d = ImageDraw.Draw(self.img)
        self.write(100, 84, "数学单元练习", 31, True, GREEN)
        self.write(1400, 84, "第 " + number[-1] + " 组", 31, True, GREEN, "rm")
        self.write(W // 2, 100, title, 58, True, INK, "mm")
        self.line(100, 174, 1400, 174, GREEN, 4)
        self.line(100, 1992, 1400, 1992, RULE)
        self.write(100, 2042, "PaperMind    /    原创演示卷", 26, True, SOFT)
        self.write(1400, 2042, "独立练习    ·    " + number, 26, False, SOFT, "rm")

    def line(self, x, y, r, b, color=INK, width=3):
        self.d.line((x, y, r, b), fill=color, width=width)

    def write(self, x, y, text, size=40, bold=False, color=INK, anchor="lm"):
        f = font(size, bold)
        box = self.d.textbbox((x, y), text, font=f, anchor=anchor)
        if box[0] < 25 or box[2] > W - 25:
            raise ValueError(f"Text outside page: {text}")
        self.d.text((x, y), text, font=f, anchor=anchor, fill=color)
        return box[2]

    def box(self, label, x, y, r, b):
        coords = [round(v) for v in (x, y, r, b)]
        if not (0 <= x < r <= W and 0 <= y < b <= H):
            raise ValueError(coords)
        self.truth.append({"kind": label, "bbox": coords})

    def section(self, y, label, *, diagram=None):
        """Include a shared diagram by supplying its right and lower edges."""
        r = self.write(100, y, label, 42, True, GREEN)
        if diagram:
            r = max(r, diagram[0])
        self.box("instruction", 94, y - 30, r + 6, diagram[1] if diagram else y + 32)

    def choice(self, y, stem, choices):
        r = self.write(122, y, stem)
        x = r + 10
        self.write(x, y, "（　　）")
        self.box("response_slot", x + 29, y - 26, x + 130, y + 27)
        r = x + 160
        for i, choice in enumerate(choices):
            end = self.write(178 + 308 * i, y + 82, "ABCD"[i] + ". " + choice, 39)
            r = max(r, end)
        self.box("question", 116, y - 28, r + 6, y + 112)

    def blank(self, y, stem, end, x=122, width=178):
        left = self.write(x, y, stem) + 8
        self.line(left, y + 22, left + width, y + 22)
        r = self.write(left + width + 8, y, end)
        self.box("question", x - 6, y - 29, r + 5, y + 33)
        self.box("response_slot", left, y - 29, left + width, y + 25)

    def word(self, y, stem, second, answer_width=1030):
        right = max(self.write(122, y, stem), self.write(183, y + 66, second))
        self.box("question", 116, y - 28, right + 6, y + 97)
        self.line(184, y + 228, 184 + answer_width, y + 228, SOFT, 2)
        self.box("response_slot", 184, y + 110, 184 + answer_width, y + 231)

    def save(self, dest):
        self.img.save(dest / (self.number + ".jpg"), quality=95, subsampling=0)
        return dict(id=self.number, title=self.title, truth=self.truth)


def decimals():
    p = Page("001", "小数与运算")
    p.section(250, "一、选择题。把正确选项的字母填在括号里。")
    p.choice(353, "1. 下列四个数中，最接近 1 的是", ["0.87", "1.12", "0.98", "1.05"])
    p.choice(550, "2. 一盒彩笔售价 7.5 元，买 4 盒应付多少元？", ["11.5", "28", "30", "32"])
    p.choice(747, "3. 与 0.36 × 5 的结果相同的算式是", ["3.6 × 5", "36 × 0.5", "0.36 × 50", "3.6 × 0.5"])
    p.choice(944, "4. 把 6.048 四舍五入到百分位，结果是", ["6.04", "6.05", "6.10", "6.48"])
    p.choice(1141, "5. 一条长 2.4 米的纸带平均分成 8 段，每段长", ["3 厘米", "30 厘米", "32 厘米", "300 厘米"])
    p.section(1360, "二、填空题。在横线上写出计算结果。")
    p.blank(1472, "1. 4.75 与 2.6 的和是", "。")
    p.blank(1607, "2. 比 8.2 少 0.65 的数是", "。")
    p.blank(1742, "3. 0.045 千克等于", "克。")
    p.blank(1877, "4. 一瓶水有 0.55 升，6 瓶水一共有", "升。")
    return p


def figures():
    p = Page("002", "图形与统计")
    p.section(248, "一、看图填空。每个小方格的边长为 1 厘米。", diagram=(1200, 643))
    for i in range(19):
        p.line(300 + i * 50, 335, 300 + i * 50, 635, RULE, 2)
    for j in range(7):
        p.line(300, 335 + j * 50, 1200, 335 + j * 50, RULE, 2)
    p.d.rectangle((350, 385, 650, 585), outline=INK, width=5)
    p.d.line([(850, 385), (850, 585), (1150, 585), (850, 385)], fill=INK, width=5)
    p.write(500, 485, "甲", 40, True, INK, "mm")
    p.write(936, 523, "乙", 40, True, INK, "mm")


    p.blank(735, "1. 长方形甲的周长是", "厘米。")
    p.blank(852, "2. 直角三角形乙的面积是", "平方厘米。")
    p.blank(969, "3. 长方形甲的面积是三角形乙面积的", "倍。")
    p.section(1105, "二、下图是图书角各类图书的数量。看图回答问题。", diagram=(1165, 1614))
    left, base = 375, 1550
    for tick in range(5):
        y = base - 70 * tick
        p.line(left, y, 1165, y, RULE if tick else INK, 2)
        p.write(left - 24, y, str(tick * 10), 28, False, SOFT, "rm")
    p.line(left, base, left, 1248)
    p.write(left, 1210, "数量（本）", 30, True, SOFT)
    for j, (cat, value) in enumerate([("科普", 30), ("文学", 36), ("艺术", 18), ("历史", 24)]):
        cx = 478 + j * 190
        y = base - value * 7
        p.d.rectangle((cx - 48, y, cx + 48, base - 3), fill="#8bbeb2", outline=GREEN, width=3)
        p.write(cx, y - 26, str(value), 29, True, INK, "mm")
        p.write(cx, base + 33, cat, 34, False, INK, "mm")

    p.blank(1685, "1. 数量最多的是", "类图书。")
    p.blank(1795, "2. 科普类图书比艺术类多", "本。")
    p.blank(1905, "3. 图书角的四类图书一共有", "本。")
    return p


def equations():
    p = Page("003", "方程与应用")
    p.section(245, "一、选择题。每题只有一个正确选项。")
    p.choice(345, "1. 若 3x + 4 = 19，则 x 的值是", ["3", "4", "5", "6"])
    p.choice(526, "2. 下列方程中，以 x = 2 为解的是", ["x + 4 = 8", "3x = 6", "2x = 8", "x - 1 = 2"])
    p.choice(707, "3. 一个数的 2 倍比 17 少 3，这个数是", ["7", "8", "9", "10"])
    p.section(895, "二、解下列方程，写出主要步骤。")
    for x, title in [(125, "1.  4x - 9 = 15"), (788, "2.  5（x + 2）= 35")]:
        end = p.write(x, 998, title, 43)
        p.box("question", x - 5, 964, end + 6, 1030)
        p.line(x, 1192, x + 545, 1192, SOFT, 2)
        p.box("response_slot", x, 1044, x + 545, 1196)
    p.section(1284, "三、解决问题。列方程并求解。")
    p.word(1381, "1. 社团买了 6 本同样的笔记本，又买了一支 8 元的笔，",
           "一共用了 50 元。每本笔记本多少元？")
    p.word(1684, "2. 一条步道长 960 米。小林先走了 240 米，剩下的路程",
           "用 9 分钟走完。后 9 分钟平均每分钟走多少米？")
    return p


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path)
    dest = parser.parse_args().output_dir
    dest.mkdir(parents=True, exist_ok=True)
    records = [fn().save(dest) for fn in (decimals, figures, equations)]
    (dest / "samples.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
