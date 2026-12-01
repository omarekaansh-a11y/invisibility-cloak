"""Core OpenCV image-processing pipeline for the Invisibility Cloak effect."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import math
from typing import Sequence

import cv2
import numpy as np


@dataclass(frozen=True)
class HSVRange:
    """Inclusive lower and upper bounds in OpenCV HSV space (H: 0-179, S/V: 0-255)."""

    lower: tuple[int, int, int]
    upper: tuple[int, int, int]


COLOR_PRESETS: dict[str, list[HSVRange]] = {
    # Red wraps around the 0/180 boundary in OpenCV's HSV hue wheel.
    "red": [
        HSVRange((0, 120, 70), (10, 255, 255)),
        HSVRange((170, 120, 70), (179, 255, 255)),
    ],
    # Bright green cloth (chroma-key style).
    "green": [
        HSVRange((35, 80, 60), (85, 255, 255)),
    ],
    # Bright blue cloth.
    "blue": [
        HSVRange((95, 100, 70), (130, 255, 255)),
    ],
}


@dataclass
class CloakConfig:
    """Runtime configuration for the invisibility cloak pipeline."""

    color: str = "red"
    ghost_mode: bool = False
    ghost_alpha: float = 0.45
    morph_kernel_size: int = 3
    dilate_iterations: int = 1
    flip_horizontal: bool = True

    def __post_init__(self) -> None:
        get_hsv_ranges(self.color)
        if not math.isfinite(self.ghost_alpha) or not (0.0 <= self.ghost_alpha <= 1.0):
            raise ValueError(f"ghost_alpha must be between 0.0 and 1.0, got {self.ghost_alpha!r}.")
        if self.morph_kernel_size < 0:
            raise ValueError(f"morph_kernel_size must be >= 0, got {self.morph_kernel_size}.")
        if self.dilate_iterations < 0:
            raise ValueError(f"dilate_iterations must be >= 0, got {self.dilate_iterations}.")


def get_hsv_ranges(color: str) -> list[HSVRange]:
    """Return the HSV color ranges for a named preset."""
    key = color.strip().lower()
    if key not in COLOR_PRESETS:
        supported = ", ".join(sorted(COLOR_PRESETS))
        raise ValueError(f"Unsupported cloak color '{color}'. Choose from: {supported}")
    return COLOR_PRESETS[key]


def create_cloak_mask(
    frame_bgr: np.ndarray,
    hsv_ranges: Sequence[HSVRange],
    *,
    morph_kernel_size: int = 3,
    dilate_iterations: int = 1,
) -> np.ndarray:
    """Create a cleaned binary mask (0 or 255) where the cloak color is white."""
    if not hsv_ranges:
        raise ValueError("hsv_ranges must contain at least one HSVRange.")

    hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)

    mask = np.zeros(frame_bgr.shape[:2], dtype=np.uint8)
    for hsv_range in hsv_ranges:
        lower = np.array(hsv_range.lower, dtype=np.uint8)
        upper = np.array(hsv_range.upper, dtype=np.uint8)
        part = cv2.inRange(hsv, lower, upper)
        mask = cv2.bitwise_or(mask, part)

    if morph_kernel_size > 0:
        kernel = np.ones((morph_kernel_size, morph_kernel_size), np.uint8)
        # Remove isolated salt-and-pepper noise, then fill small holes inside the cloak.
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=2)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
        if dilate_iterations > 0:
            mask = cv2.dilate(mask, kernel, iterations=dilate_iterations)

    return mask


def apply_invisibility_effect(
    frame_bgr: np.ndarray,
    background_bgr: np.ndarray,
    mask: np.ndarray,
    *,
    ghost_mode: bool = False,
    ghost_alpha: float = 0.45,
) -> np.ndarray:
    """Composite the static background onto the masked cloak region of the frame."""
    if frame_bgr.shape != background_bgr.shape:
        raise ValueError(
            f"Frame shape {frame_bgr.shape} does not match background shape {background_bgr.shape}."
        )
    if mask.shape[:2] != frame_bgr.shape[:2]:
        raise ValueError(
            f"Mask shape {mask.shape[:2]} does not match frame dimensions {frame_bgr.shape[:2]}."
        )

    if not math.isfinite(ghost_alpha) or not (0.0 <= ghost_alpha <= 1.0):
        raise ValueError(f"ghost_alpha must be between 0.0 and 1.0, got {ghost_alpha!r}.")

    invisible_frame = frame_bgr.copy()
    cv2.copyTo(background_bgr, mask, invisible_frame)

    if ghost_mode:
        return cv2.addWeighted(frame_bgr, float(ghost_alpha), invisible_frame, 1.0 - float(ghost_alpha), 0)

    return invisible_frame


def capture_background(
    cap: cv2.VideoCapture,
    warmup_frames: int = 30,
    *,
    flip_horizontal: bool = True,
) -> np.ndarray:
    """Capture an empty background frame after letting camera auto-exposure settle."""
    if warmup_frames < 1:
        raise ValueError(f"warmup_frames must be >= 1, got {warmup_frames}.")

    recent_frames: deque[np.ndarray] = deque(maxlen=10)
    for _ in range(warmup_frames):
        ret, frame = cap.read()
        if ret and frame is not None:
            recent_frames.append(frame)

    if not recent_frames:
        raise RuntimeError("Failed to capture background frame from video source.")

    # Median over the last few frames suppresses transient sensor noise.
    background = np.median(np.stack(list(recent_frames), axis=0), axis=0).astype(np.uint8)
    if flip_horizontal:
        background = cv2.flip(background, 1)
    return background
