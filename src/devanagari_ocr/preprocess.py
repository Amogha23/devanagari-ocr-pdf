"""Image preprocessing tuned for Devanagari OCR (preserves shirorekha & matras)."""

from __future__ import annotations

import cv2
import numpy as np


def to_grayscale(img: np.ndarray) -> np.ndarray:
    """Convert an RGB or RGBA image to single-channel uint8 grayscale."""
    if img.ndim == 2:
        return img.copy()
    if img.ndim == 3 and img.shape[2] == 3:
        return cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    if img.ndim == 3 and img.shape[2] == 4:
        return cv2.cvtColor(img, cv2.COLOR_RGBA2GRAY)
    raise ValueError(f"Unsupported image shape: {img.shape}")


def _rotate_white_bg(gray: np.ndarray, angle_deg: float) -> np.ndarray:
    """Rotate a grayscale image around its center using a white background fill."""
    h, w = gray.shape[:2]
    center = (w / 2.0, h / 2.0)
    matrix = cv2.getRotationMatrix2D(center, angle_deg, 1.0)
    return cv2.warpAffine(
        gray,
        matrix,
        (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=255,
    )


def estimate_skew_angle(gray: np.ndarray, max_angle: float = 10.0) -> float:
    """Estimate page skew angle in degrees via horizontal projection variance.

    Devanagari lines feature strong horizontal shirorekha bars, so the true
    horizontal orientation sharply maximizes variance across row sums.
    """
    h, w = gray.shape[:2]
    # Downscale large pages for fast angle estimation.
    scale = min(1.0, 1200.0 / max(h, w))
    small = (
        cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        if scale < 1.0
        else gray
    )
    _, binary = cv2.threshold(small, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # Bail out cleanly on nearly blank pages.
    if int(np.count_nonzero(binary)) < 250:
        return 0.0

    def score(angle: float) -> float:
        rotated = cv2.warpAffine(
            binary,
            cv2.getRotationMatrix2D(
                (binary.shape[1] / 2.0, binary.shape[0] / 2.0), angle, 1.0
            ),
            (binary.shape[1], binary.shape[0]),
            flags=cv2.INTER_NEAREST,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=0,
        )
        row_sums = rotated.sum(axis=1, dtype=np.float64)
        # Difference-of-squares rewards sharp horizontal line edges & inter-line gaps.
        return float(np.sum(np.diff(row_sums) ** 2))

    # Coarse search: 1.0 degree increments
    coarse_angles = np.arange(-max_angle, max_angle + 0.001, 1.0)
    best_angle = max(coarse_angles, key=lambda a: score(float(a)))

    # Fine search: 0.2 degree increments around coarse best
    fine_start = max(-max_angle, float(best_angle) - 1.0)
    fine_end = min(max_angle, float(best_angle) + 1.0)
    fine_angles = np.arange(fine_start, fine_end + 0.001, 0.2)
    best_fine = float(max(fine_angles, key=lambda a: score(float(a))))

    # Skip negligible rotation to avoid resampling blur on crisp scans.
    return best_fine if abs(best_fine) >= 0.3 else 0.0


def apply_threshold(gray: np.ndarray, mode: str = "otsu") -> np.ndarray:
    """Binarize grayscale image according to the selected strategy."""
    mode = mode.lower()
    if mode == "none":
        return gray
    if mode == "otsu":
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        return binary
    if mode == "adaptive":
        return cv2.adaptiveThreshold(
            gray,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            blockSize=31,
            C=15,
        )
    raise ValueError(f"Unknown threshold mode '{mode}'. Choose from: otsu, adaptive, none.")


def add_white_border(gray: np.ndarray, border_px: int = 20) -> np.ndarray:
    """Pad image with a clean white margin to help Tesseract segment edge lines."""
    if border_px <= 0:
        return gray
    return cv2.copyMakeBorder(
        gray,
        border_px,
        border_px,
        border_px,
        border_px,
        borderType=cv2.BORDER_CONSTANT,
        value=255,
    )


def preprocess_image(
    img: np.ndarray,
    *,
    deskew: bool = True,
    denoise: bool = True,
    threshold: str = "otsu",
    border_px: int = 20,
) -> tuple[np.ndarray, float]:
    """Run the preprocessing pipeline and return (processed_gray_image, applied_skew_deg)."""
    gray = to_grayscale(img)

    if denoise:
        # Gentle bilateral denoising smooths paper grain without breaking thin matras/dots.
        gray = cv2.bilateralFilter(gray, d=5, sigmaColor=40, sigmaSpace=40)

    skew_angle = 0.0
    if deskew:
        skew_angle = estimate_skew_angle(gray)
        if abs(skew_angle) >= 0.3:
            gray = _rotate_white_bg(gray, skew_angle)

    processed = apply_threshold(gray, mode=threshold)
    processed = add_white_border(processed, border_px=border_px)
    return processed, skew_angle
