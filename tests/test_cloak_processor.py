"""Unit tests for the invisibility cloak image-processing pipeline."""

from __future__ import annotations

import numpy as np
import pytest

from cloak_processor import (
    apply_invisibility_effect,
    create_cloak_mask,
    get_hsv_ranges,
)
from invisibility_cloak import parse_args


def _solid_frame(height: int, width: int, bgr: tuple[int, int, int]) -> np.ndarray:
    frame = np.zeros((height, width, 3), dtype=np.uint8)
    frame[:, :] = bgr
    return frame


@pytest.mark.parametrize(
    ("color_name", "cloak_bgr", "other_bgr"),
    [
        ("red", (0, 0, 220), (180, 140, 90)),
        ("green", (0, 220, 0), (180, 140, 90)),
        ("blue", (220, 0, 0), (60, 180, 180)),
    ],
)
def test_cloak_region_replaced_with_background(
    color_name: str,
    cloak_bgr: tuple[int, int, int],
    other_bgr: tuple[int, int, int],
) -> None:
    background = _solid_frame(60, 60, (40, 40, 40))
    frame = _solid_frame(60, 60, other_bgr)
    # Place a 20x20 cloak patch in the center.
    frame[20:40, 20:40] = cloak_bgr

    mask = create_cloak_mask(frame, get_hsv_ranges(color_name))
    output = apply_invisibility_effect(frame, background, mask)

    # Center of the cloak should now show the static background.
    assert np.array_equal(output[30, 30], np.array([40, 40, 40], dtype=np.uint8))
    # Uncloaked region should remain untouched.
    assert np.array_equal(output[5, 5], np.array(other_bgr, dtype=np.uint8))


def test_morphological_open_removes_isolated_noise() -> None:
    background = _solid_frame(40, 40, (25, 25, 25))
    frame = _solid_frame(40, 40, (200, 200, 200))
    # Single stray red pixel (sensor noise).
    frame[20, 20] = (0, 0, 255)

    mask = create_cloak_mask(frame, get_hsv_ranges("red"), morph_kernel_size=3)
    assert np.count_nonzero(mask) == 0

    output = apply_invisibility_effect(frame, background, mask)
    assert np.array_equal(output[20, 20], np.array([0, 0, 255], dtype=np.uint8))


def test_ghost_mode_blends_foreground_and_background() -> None:
    background = _solid_frame(40, 40, (0, 0, 0))
    frame = _solid_frame(40, 40, (0, 0, 200))  # Pure red frame

    mask = create_cloak_mask(frame, get_hsv_ranges("red"))
    output = apply_invisibility_effect(
        frame, background, mask, ghost_mode=True, ghost_alpha=0.5
    )

    # 50% red (0, 0, 200) + 50% black (0, 0, 0) -> ~(0, 0, 100)
    center_pixel = output[20, 20]
    assert center_pixel[0] == 0
    assert center_pixel[1] == 0
    assert 98 <= center_pixel[2] <= 102


def test_invalid_color_raises_value_error() -> None:
    with pytest.raises(ValueError, match="Unsupported cloak color"):
        get_hsv_ranges("purple")


def test_mismatched_shapes_raise_value_error() -> None:
    frame = _solid_frame(20, 20, (0, 0, 0))
    background = _solid_frame(30, 30, (0, 0, 0))
    mask = np.zeros((20, 20), dtype=np.uint8)

    with pytest.raises(ValueError, match="does not match background shape"):
        apply_invisibility_effect(frame, background, mask)


def test_cli_parse_args() -> None:
    args = parse_args(["--color", "green", "--ghost", "--alpha", "0.3", "--no-flip"])
    assert args.color == "green"
    assert args.ghost is True
    assert args.alpha == pytest.approx(0.3)
    assert args.no_flip is True
