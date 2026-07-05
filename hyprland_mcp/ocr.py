"""OCR via Tesseract — extract text and bounding boxes from screenshots."""

import io

import pytesseract
from PIL import Image as PILImage, ImageOps, ImageFilter

from .errors import require_tool


def _check_tesseract():
    require_tool("tesseract")


def _preprocess_for_ocr(img: PILImage.Image) -> PILImage.Image:
    """Preprocess image for better OCR accuracy, especially on dark themes.

    - Upscales 2x so Tesseract sees larger text
    - Inverts dark backgrounds (Tesseract prefers dark-on-light)
    - Sharpens edges
    """
    # Upscale 2x for better OCR on small UI text
    w, h = img.size
    img = img.resize((w * 2, h * 2), PILImage.LANCZOS)

    # Convert to grayscale
    gray = img.convert("L")

    # Detect dark theme and invert
    pixels = list(gray.getdata())
    avg_brightness = sum(pixels) / len(pixels)
    if avg_brightness < 128:
        gray = ImageOps.invert(gray)

    # Sharpen
    gray = gray.filter(ImageFilter.SHARPEN)

    return gray


def extract_text(image_bytes: bytes) -> str:
    """Run OCR on image bytes, return plain text."""
    _check_tesseract()
    img = PILImage.open(io.BytesIO(image_bytes))
    processed = _preprocess_for_ocr(img)
    return pytesseract.image_to_string(processed).strip()


def extract_boxes(image_bytes: bytes, scale: float = 1.0) -> list[dict]:
    """Run OCR and return word-level bounding boxes.

    Returns list of {"text", "x", "y", "w", "h", "conf"} dicts.
    Coordinates are in original image space (upscale is compensated internally).
    Filters out low-confidence noise (conf < 30).
    """
    _check_tesseract()
    img = PILImage.open(io.BytesIO(image_bytes))
    processed = _preprocess_for_ocr(img)
    # processed is 2x upscaled, so OCR coordinates are 2x
    data = pytesseract.image_to_data(processed, output_type=pytesseract.Output.DICT)

    boxes = []
    n = len(data["text"])
    # Scale factor: OCR runs on 2x image, we need original coords
    # Also apply any external scale (from screenshot resize)
    inv_scale = 0.5  # 2x upscale → divide by 2
    if scale != 1.0:
        inv_scale *= (1.0 / scale)

    for i in range(n):
        text = data["text"][i].strip()
        conf = int(data["conf"][i])
        if not text or conf < 30:
            continue
        boxes.append({
            "text": text,
            "x": int(data["left"][i] * inv_scale),
            "y": int(data["top"][i] * inv_scale),
            "w": int(data["width"][i] * inv_scale),
            "h": int(data["height"][i] * inv_scale),
            "conf": conf,
        })

    return boxes


def find_text(
    boxes: list[dict],
    target: str,
    *,
    case_sensitive: bool = False,
) -> list[dict]:
    """Find bounding boxes matching target text.

    Supports multi-word matching by looking at consecutive boxes on the same line.
    Returns matches sorted by confidence (highest first).
    """
    target_words = target.split()
    if not case_sensitive:
        target_words = [w.lower() for w in target_words]

    if len(target_words) == 1:
        # Single word — simple substring match
        matches = []
        for box in boxes:
            text = box["text"] if case_sensitive else box["text"].lower()
            if target_words[0] in text:
                matches.append(box)
        matches.sort(key=lambda b: b["conf"], reverse=True)
        return matches

    # Multi-word — find consecutive boxes that form the phrase
    matches = []
    for i in range(len(boxes) - len(target_words) + 1):
        span = boxes[i:i + len(target_words)]
        texts = [b["text"] if case_sensitive else b["text"].lower() for b in span]

        # Check if all words match and boxes are roughly on the same line
        if texts == target_words:
            y_values = [b["y"] for b in span]
            if max(y_values) - min(y_values) < span[0]["h"] * 1.5:
                # Merge all words into one bounding box with padding
                x = span[0]["x"]
                y = min(b["y"] for b in span)
                right = max(b["x"] + b["w"] for b in span)
                bottom = max(b["y"] + b["h"] for b in span)
                # Pad by 4px for better click targets
                pad = 4
                x = max(0, x - pad)
                y = max(0, y - pad)
                avg_conf = sum(b["conf"] for b in span) // len(span)
                matches.append({
                    "text": " ".join(b["text"] for b in span),
                    "x": x, "y": y,
                    "w": (right - x) + pad * 2, "h": (bottom - y) + pad * 2,
                    "conf": avg_conf,
                })

    matches.sort(key=lambda b: b["conf"], reverse=True)
    return matches
