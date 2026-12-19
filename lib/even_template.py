import os
import tempfile
from pathlib import Path

import cv2
import numpy as np


def even_template_path(sub_mode, key):
    local_data = os.getenv("LOCALAPPDATA")
    directory = Path(local_data) if local_data else Path.home() / "AppData" / "Local"
    folder = "Farm" if sub_mode == "farm" else sub_mode
    return directory / "Rubitdd-Bot" / "even" / folder / f"{key}.png"


def validate_template(image):
    if image is None or min(image.shape[:2]) < 8:
        raise ValueError("ภาพต้องมีขนาดอย่างน้อย 8 × 8 พิกเซล")
    if np.array_equal(image, np.broadcast_to(image[0, 0], image.shape)):
        raise ValueError("ภาพเป็นสีเดียว กรุณาเลือกกรอบที่เห็นปุ่มชัดเจน")


def read_template(path):
    data = Path(path).read_bytes()
    if not data.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")):
        raise ValueError("กรุณาเลือกไฟล์ PNG หรือ JPG ที่เปิดได้")
    image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("เปิดไฟล์ภาพไม่ได้")
    validate_template(image)
    return image


def read_override(path):
    """Return the decoded override and whether there was a file to read."""
    try:
        return read_template(path), True
    except FileNotFoundError:
        return None, False
    except (OSError, ValueError, cv2.error):
        return None, True


def encode_png(image):
    success, encoded = cv2.imencode(".png", image)
    if not success:
        raise ValueError("บันทึกภาพเป็น PNG ไม่สำเร็จ")
    return encoded.tobytes()


def save_template(path, image):
    validate_template(image)
    data = encode_png(image)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write next to the destination so replace is atomic, including on Windows.
    file = tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False)
    temporary_path = Path(file.name)
    try:
        with file:
            file.write(data)
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)


def selection_bounds(start, end, size):
    """Sort drag coordinates and clip them to the displayed image edges."""
    width, height = size
    left, right = sorted(min(max(x, 0), width) for x in (start[0], end[0]))
    top, bottom = sorted(min(max(y, 0), height) for y in (start[1], end[1]))
    return left, top, right, bottom


def crop_template(image, bounds, preview_size):
    left, top, right, bottom = bounds
    if left == right or top == bottom:
        raise ValueError("ลากกรอบให้ครอบพื้นที่ของปุ่มที่เลือก")
    width, height = preview_size
    source_height, source_width = image.shape[:2]
    # Round the outer edge up to keep all pixels covered by the preview selection.
    return image[
        top * source_height // height : (bottom * source_height + height - 1) // height,
        left * source_width // width : (right * source_width + width - 1) // width,
    ]
