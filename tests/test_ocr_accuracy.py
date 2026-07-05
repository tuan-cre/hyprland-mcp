#!/usr/bin/env python3
"""Visual OCR accuracy test — overlays bounding boxes on screenshots.

Takes a screenshot via grim, runs OCR via pytesseract, draws detected
text boxes on the image, and saves for visual inspection.

Usage:
    python tests/test_ocr_accuracy.py [--window CLASS] [--monitor NAME]
"""

import asyncio
import io
import sys
import os
import tempfile
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter


async def capture(window=None, monitor=None):
    """Capture screenshot via grim, return PIL Image."""
    cmd = ["grim", "-t", "png", "-l", "0"]
    if window:
        # Get window geometry from hyprctl
        proc = await asyncio.create_subprocess_exec(
            "hyprctl", "clients", "-j",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await proc.communicate()
        import json
        clients = json.loads(stdout)
        for c in clients:
            if window.startswith("class:"):
                target = window[6:]
                if c["class"].lower() == target.lower():
                    x, y = c["at"]
                    w, h = c["size"]
                    cmd.extend(["-g", f"{x},{y} {w}x{h}"])
                    break
            elif c["class"].lower() == window.lower():
                x, y = c["at"]
                w, h = c["size"]
                cmd.extend(["-g", f"{x},{y} {w}x{h}"])
                break
    elif monitor:
        cmd.extend(["-o", monitor])
    cmd.append("-")

    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"grim failed: {stderr.decode()}")
    return Image.open(io.BytesIO(stdout))


def preprocess(img):
    """Preprocess for OCR (2x upscale, invert dark, sharpen)."""
    w, h = img.size
    img = img.resize((w * 2, h * 2), Image.LANCZOS)
    gray = img.convert("L")
    pixels = list(gray.getdata())
    if sum(pixels) / len(pixels) < 128:
        gray = ImageOps.invert(gray)
    gray = gray.filter(ImageFilter.SHARPEN)
    return gray


def ocr_with_boxes(img):
    """Run Tesseract, return word-level boxes in original coords."""
    import pytesseract

    processed = preprocess(img)
    data = pytesseract.image_to_data(processed, output_type=pytesseract.Output.DICT)

    boxes = []
    for i in range(len(data["text"])):
        text = data["text"][i].strip()
        conf = int(data["conf"][i])
        if not text or conf < 30:
            continue
        boxes.append({
            "text": text,
            "x": int(data["left"][i] // 2),  # undo 2x upscale
            "y": int(data["top"][i] // 2),
            "w": int(data["width"][i] // 2),
            "h": int(data["height"][i] // 2),
            "conf": conf,
        })
    return boxes


def merge_lines(boxes):
    """Merge consecutive words into lines."""
    boxes.sort(key=lambda b: (b["y"], b["x"]))
    merged = []
    i = 0
    while i < len(boxes):
        b = boxes[i]
        text, x, y, w, h, conf = b["text"], b["x"], b["y"], b["w"], b["h"], b["conf"]
        while i + 1 < len(boxes):
            nb = boxes[i + 1]
            if abs(nb["y"] - y) < 5 and (nb["x"] - (x + w)) < 20:
                text += " " + nb["text"]
                new_w = (nb["x"] + nb["w"]) - x
                if new_w > 0:
                    w = new_w
                h = max(h, nb["h"])
                conf = min(conf, nb["conf"])
                i += 1
            else:
                break
        merged.append({"text": text, "x": x, "y": y, "w": max(w, 1), "h": max(h, 1), "conf": conf})
        i += 1
    return merged


async def main():
    parser = argparse.ArgumentParser(description="OCR accuracy test")
    parser.add_argument("--window", help="Window class to capture (e.g. class:helium)")
    parser.add_argument("--monitor", help="Monitor to capture")
    parser.add_argument("--output", default="/tmp/ocr_accuracy_test.png")
    args = parser.parse_args()

    print("1. Taking screenshot...")
    img = await capture(window=args.window, monitor=args.monitor)
    print(f"   {img.size[0]}x{img.size[1]}")

    print("2. Running OCR...")
    boxes = ocr_with_boxes(img)
    print(f"   {len(boxes)} word-level boxes")
    merged = merge_lines(boxes)
    print(f"   {len(merged)} merged lines")

    # Draw boxes
    vis = img.copy().convert("RGB")
    draw = ImageDraw.Draw(vis)
    try:
        font = ImageFont.truetype("/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf", 14)
    except OSError:
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
        except OSError:
            font = ImageFont.load_default()

    colors = [
        (255, 80, 80), (80, 255, 80), (80, 80, 255),
        (255, 255, 80), (255, 80, 255), (80, 255, 255),
    ]

    for i, b in enumerate(merged):
        color = colors[i % len(colors)]
        x, y, w, h = b["x"], b["y"], max(b["w"], 1), max(b["h"], 1)
        draw.rectangle([x, y, x + w, y + h], outline=color, width=2)
        label = f"{b['text']} ({b['conf']}%)"
        draw.text((x, max(0, y - 16)), label, fill=color, font=font)

    vis.save(args.output)
    print(f"\n3. Saved: {args.output}")
    print("   Compare the boxes against actual text positions in the image.\n")
    print("4. Detected text:")
    for b in merged:
        print(f"   [{b['conf']:3d}%] ({b['x']:4d},{b['y']:4d}) {b['w']:3d}x{b['h']:<3d}  {b['text']}")


if __name__ == "__main__":
    asyncio.run(main())
