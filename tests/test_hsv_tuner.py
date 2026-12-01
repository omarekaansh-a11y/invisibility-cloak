"""Unit tests for the pure helper functions in hsv_tuner."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

_ROOT = str(Path(__file__).resolve().parent.parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from cloak_processor import HSVRange, get_hsv_ranges
from hsv_tuner import (
    build_hsv_range_from_trackbars,
    clamp_hsv_bounds,
    compose_tuner_frame,
    format_hsv_range,
    initial_trackbar_values,
    parse_args,
)


def test_parse_args_defaults() -> None:
    args = parse_args([])
    assert args.color == "red"
    assert args.camera == 0
    assert args.video is None
    assert args.no_flip is False


def test_parse_args_custom_values() -> None:
    args = parse_args(
        ["--color", "blue", "--camera", "2", "--video", "sample.mp4", "--no-flip"]
    )
    assert args.color == "blue"
    assert args.camera == 2
    assert args.video == "sample.mp4"
    assert args.no_flip is True


def test_clamp_hsv_bounds_within_limits() -> None:
    assert clamp_hsv_bounds(10, 50, 80, 200, 60, 255) == (10, 50, 80, 200, 60, 255)


def test_clamp_hsv_bounds_out_of_range_and_inverted() -> None:
    # Negative values clamp to 0; >179 hue clamps to 179; >255 S/V clamp to 255.
    assert clamp_hsv_bounds(-5, 220, -10, 300, 100, 400) == (0, 179, 0, 255, 100, 255)
    # When min > max, upper is raised to match min.
    assert clamp_hsv_bounds(120, 40, 200, 100, 150, 50) == (120, 120, 200, 200, 150, 150)


def test_build_hsv_range_from_trackbars() -> None:
    result = build_hsv_range_from_trackbars(35, 85, 80, 255, 60, 255)
    assert result == HSVRange(lower=(35, 80, 60), upper=(85, 255, 255))


def test_build_hsv_range_from_trackbars_clamps_inputs() -> None:
    result = build_hsv_range_from_trackbars(190, 10, 50, 300, -1, 200)
    assert result == HSVRange(lower=(179, 50, 0), upper=(179, 255, 200))


@pytest.mark.parametrize("color", ["red", "green", "blue"])
def test_initial_trackbar_values_matches_preset(color: str) -> None:
    expected = get_hsv_ranges(color)[0]
    vals = initial_trackbar_values(color)
    assert vals == (
        expected.lower[0],
        expected.upper[0],
        expected.lower[1],
        expected.upper[1],
        expected.lower[2],
        expected.upper[2],
    )


def test_initial_trackbar_values_invalid_color() -> None:
    with pytest.raises(ValueError, match="Unsupported cloak color"):
        initial_trackbar_values("yellow")


def test_format_hsv_range() -> None:
    hsv_range = HSVRange((35, 80, 60), (85, 255, 255))
    assert format_hsv_range(hsv_range) == "HSVRange((35, 80, 60), (85, 255, 255))"


def test_compose_tuner_frame_stacks_frame_and_mask() -> None:
    frame = np.zeros((40, 50, 3), dtype=np.uint8)
    mask = np.full((40, 50), 255, dtype=np.uint8)
    hsv_range = HSVRange((0, 120, 70), (10, 255, 255))

    combined = compose_tuner_frame(frame, mask, hsv_range)
    assert combined.shape == (40, 100, 3)
    assert combined.dtype == np.uint8
    # Bottom-right pixel belongs to the white mask panel (below the 30px HUD bar).
    assert np.array_equal(combined[35, 75], np.array([255, 255, 255], dtype=np.uint8))


def test_compose_tuner_frame_mismatched_shape_raises() -> None:
    frame = np.zeros((40, 50, 3), dtype=np.uint8)
    mask = np.zeros((30, 50), dtype=np.uint8)
    hsv_range = HSVRange((0, 0, 0), (179, 255, 255))

    with pytest.raises(ValueError, match="does not match frame dimensions"):
        compose_tuner_frame(frame, mask, hsv_range)
