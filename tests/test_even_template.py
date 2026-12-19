import cv2
import numpy as np
import pytest

from lib.even_template import (
    crop_template,
    even_template_path,
    read_override,
    read_template,
    save_template,
    selection_bounds,
)


def test_saved_template_round_trips_and_replaces_image(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "ข้อมูล"))
    path = even_template_path("farm", "farm-1")
    assert path.relative_to(tmp_path).parts == ("ข้อมูล", "Rubitdd-Bot", "even", "Farm", "farm-1.png")
    image = np.arange(12 * 18 * 3, dtype=np.uint8).reshape(12, 18, 3)

    save_template(path, image)
    np.testing.assert_array_equal(read_template(path), image)

    replacement = image[:, ::-1, :]
    save_template(path, replacement)
    np.testing.assert_array_equal(read_template(path), replacement)
    assert list(path.parent.iterdir()) == [path]


def test_invalid_image_keeps_previous_template(tmp_path):
    path = tmp_path / "farm-1.png"
    image = np.arange(12 * 18 * 3, dtype=np.uint8).reshape(12, 18, 3)
    save_template(path, image)

    with pytest.raises(ValueError):
        save_template(path, np.full((18, 18, 3), [0, 128, 255], dtype=np.uint8))
    np.testing.assert_array_equal(read_template(path), image)


@pytest.mark.parametrize("data", [b"not a PNG", b"\x89PNG\r\n\x1a\n"])
def test_unreadable_png_is_rejected(tmp_path, data):
    path = tmp_path / "broken.png"
    path.write_bytes(data)

    with pytest.raises(ValueError):
        read_template(path)


def test_activity_overrides_are_independent_and_fall_back_per_button(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    keys = ("activity-1", "roll", "activity-2", "activity-3")
    paths = {key: even_template_path("activity", key) for key in keys}
    assert paths["roll"] == tmp_path / "Rubitdd-Bot" / "even" / "activity" / "roll.png"
    farm = even_template_path("farm", "farm-1")
    image = np.arange(12 * 18 * 3, dtype=np.uint8).reshape(12, 18, 3)
    save_template(farm, image)
    for key, path in paths.items():
        assert read_override(path) == (None, False), key
        save_template(path, image)

    paths["roll"].unlink()
    paths["activity-2"].write_bytes(b"damaged image")
    assert read_override(paths["roll"]) == (None, False)
    assert read_override(paths["activity-2"]) == (None, True)
    np.testing.assert_array_equal(read_override(paths["activity-1"])[0], image)
    np.testing.assert_array_equal(read_override(paths["activity-3"])[0], image)
    np.testing.assert_array_equal(read_override(farm)[0], image)


@pytest.mark.parametrize("suffix", [".jpg", ".jpeg"])
def test_jpeg_import_saves_decoded_pixels_as_png(tmp_path, suffix):
    source = tmp_path / f"ปุ่ม{suffix}"
    pixels = np.arange(12 * 18 * 3, dtype=np.uint8).reshape(12, 18, 3)
    encoded, jpeg = cv2.imencode(".jpg", pixels)
    assert encoded
    source.write_bytes(jpeg.tobytes())

    imported = read_template(source)
    target = tmp_path / "activity-1.png"
    save_template(target, imported)

    assert target.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    np.testing.assert_array_equal(read_template(target), imported)


def test_reverse_drag_on_scaled_preview_crops_original_pixels():
    image = np.arange(21 * 31 * 3, dtype=np.uint8).reshape(21, 31, 3)
    preview_size = (15, 10)
    bounds = selection_bounds((19, 8), (3, -2), preview_size)

    assert bounds == (3, 0, 15, 8)
    np.testing.assert_array_equal(crop_template(image, bounds, preview_size), image[:17, 6:])


def test_crop_rejects_empty_selection():
    image = np.zeros((20, 20, 3), dtype=np.uint8)

    with pytest.raises(ValueError):
        crop_template(image, (3, 2, 3, 8), (10, 10))
