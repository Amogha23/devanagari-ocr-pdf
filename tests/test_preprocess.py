"""Unit tests for OpenCV preprocessing and Devanagari-aware deskewing."""

from __future__ import annotations

import cv2
import numpy as np
import pytest

from devanagari_ocr.preprocess import (
    apply_threshold,
    estimate_skew_angle,
    preprocess_image,
    to_grayscale,
)


def _synthetic_text_lines_image(angle_deg: float = 0.0) -> np.ndarray:
    """Create a white canvas with horizontal black bars simulating Devanagari shirorekha lines."""
    img = np.full((800, 1000), 255, dtype=np.uint8)
    for y in range(120, 700, 70):
        cv2.line(img, (100, y), (880, y), 0, thickness=4)
        for x in range(110, 860, 45):
            cv2.rectangle(img, (x, y + 4), (x + 20, y + 28), 0, thickness=-1)

    if abs(angle_deg) > 0.01:
        mat = cv2.getRotationMatrix2D((500.0, 400.0), angle_deg, 1.0)
        img = cv2.warpAffine(
            img,
            mat,
            (1000, 800),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=255,
        )
    return img


def test_to_grayscale_handles_rgb_and_gray() -> None:
    gray = np.zeros((10, 12), dtype=np.uint8)
    assert to_grayscale(gray).shape == (10, 12)

    rgb = np.zeros((10, 12, 3), dtype=np.uint8)
    assert to_grayscale(rgb).shape == (10, 12)

    with pytest.raises(ValueError):
        to_grayscale(np.zeros((10, 12, 5), dtype=np.uint8))


def test_estimate_skew_angle_detects_rotation() -> None:
    tilted = _synthetic_text_lines_image(angle_deg=3.5)
    detected = estimate_skew_angle(tilted, max_angle=8.0)
    # Applying detected angle should undo the +3.5 degree rotation.
    assert abs(detected + 3.5) <= 0.8, f"Expected near -3.5°, got {detected}°"


def test_estimate_skew_angle_blank_page_is_zero() -> None:
    blank = np.full((600, 500), 255, dtype=np.uint8)
    assert estimate_skew_angle(blank) == 0.0


@pytest.mark.parametrize("mode", ["otsu", "adaptive", "none"])
def test_apply_threshold_modes(mode: str) -> None:
    img = _synthetic_text_lines_image()
    out = apply_threshold(img, mode=mode)
    assert out.shape == img.shape
    assert out.dtype == np.uint8


def test_apply_threshold_invalid_mode() -> None:
    with pytest.raises(ValueError):
        apply_threshold(np.full((10, 10), 255, dtype=np.uint8), mode="bogus")


def test_preprocess_image_adds_border_and_deskews() -> None:
    tilted_rgb = cv2.cvtColor(_synthetic_text_lines_image(angle_deg=-4.0), cv2.COLOR_GRAY2RGB)
    processed, angle = preprocess_image(tilted_rgb, deskew=True, denoise=True, threshold="otsu", border_px=15)
    assert processed.ndim == 2
    assert processed.shape == (tilted_rgb.shape[0] + 30, tilted_rgb.shape[1] + 30)
    assert abs(angle - 4.0) <= 0.8
