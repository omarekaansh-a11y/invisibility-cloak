"""Interactive HSV calibration tool for tuning Invisibility Cloak color ranges."""

from __future__ import annotations

import argparse
import sys

import cv2
import numpy as np

from cloak_processor import (
    COLOR_PRESETS,
    HSVRange,
    create_cloak_mask,
    get_hsv_ranges,
)

WINDOW_NAME = "HSV Tuner"
TRACKBAR_H_MIN = "H Min"
TRACKBAR_H_MAX = "H Max"
TRACKBAR_S_MIN = "S Min"
TRACKBAR_S_MAX = "S Max"
TRACKBAR_V_MIN = "V Min"
TRACKBAR_V_MAX = "V Max"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for the HSV tuner."""
    parser = argparse.ArgumentParser(
        description="Interactive OpenCV HSV trackbar tuner for cloak color calibration."
    )
    parser.add_argument(
        "-c",
        "--color",
        choices=sorted(COLOR_PRESETS),
        default="red",
        help="Color preset used to initialize trackbars (default: red).",
    )
    parser.add_argument(
        "--camera",
        type=int,
        default=0,
        help="Webcam device index (default: 0).",
    )
    parser.add_argument(
        "--video",
        type=str,
        default=None,
        help="Optional path to a video file instead of a live webcam.",
    )
    parser.add_argument(
        "--no-flip",
        action="store_true",
        help="Disable horizontal mirror flipping.",
    )
    return parser.parse_args(argv)


def clamp_hsv_bounds(
    h_min: int,
    h_max: int,
    s_min: int,
    s_max: int,
    v_min: int,
    v_max: int,
) -> tuple[int, int, int, int, int, int]:
    """Clamp HSV bounds to OpenCV ranges (H: 0-179, S/V: 0-255) with min <= max."""
    h_lo = max(0, min(179, int(h_min)))
    h_hi = max(0, min(179, int(h_max)))
    s_lo = max(0, min(255, int(s_min)))
    s_hi = max(0, min(255, int(s_max)))
    v_lo = max(0, min(255, int(v_min)))
    v_hi = max(0, min(255, int(v_max)))

    if h_lo > h_hi:
        h_hi = h_lo
    if s_lo > s_hi:
        s_hi = s_lo
    if v_lo > v_hi:
        v_hi = v_lo

    return (h_lo, h_hi, s_lo, s_hi, v_lo, v_hi)


def build_hsv_range_from_trackbars(
    h_min: int,
    h_max: int,
    s_min: int,
    s_max: int,
    v_min: int,
    v_max: int,
) -> HSVRange:
    """Build a validated HSVRange from raw trackbar values."""
    h_lo, h_hi, s_lo, s_hi, v_lo, v_hi = clamp_hsv_bounds(
        h_min, h_max, s_min, s_max, v_min, v_max
    )
    return HSVRange(lower=(h_lo, s_lo, v_lo), upper=(h_hi, s_hi, v_hi))


def initial_trackbar_values(color: str) -> tuple[int, int, int, int, int, int]:
    """Return initial (h_min, h_max, s_min, s_max, v_min, v_max) for a preset."""
    ranges = get_hsv_ranges(color)
    first = ranges[0]
    return clamp_hsv_bounds(
        first.lower[0],
        first.upper[0],
        first.lower[1],
        first.upper[1],
        first.lower[2],
        first.upper[2],
    )


def format_hsv_range(hsv_range: HSVRange) -> str:
    """Format an HSVRange as a copy-pasteable tuple representation."""
    return f"HSVRange({hsv_range.lower}, {hsv_range.upper})"


def compose_tuner_frame(
    frame_bgr: np.ndarray,
    mask: np.ndarray,
    hsv_range: HSVRange,
) -> np.ndarray:
    """Combine the original frame and binary mask side-by-side with an HSV HUD."""
    if mask.shape[:2] != frame_bgr.shape[:2]:
        raise ValueError(
            f"Mask shape {mask.shape[:2]} does not match frame dimensions {frame_bgr.shape[:2]}."
        )

    mask_bgr = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
    combined = np.hstack((frame_bgr, mask_bgr))

    hud_text = (
        f"Lower: {hsv_range.lower} | Upper: {hsv_range.upper} | [Q / Esc] Quit & Print"
    )
    cv2.rectangle(combined, (0, 0), (combined.shape[1], 30), (20, 20, 20), -1)
    cv2.putText(
        combined,
        hud_text,
        (10, 20),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (240, 240, 240),
        1,
        cv2.LINE_AA,
    )
    return combined


def _noop(_value: int) -> None:
    """OpenCV trackbar callback placeholder."""


def run_tuner(
    *,
    color: str = "red",
    camera_index: int = 0,
    video_path: str | None = None,
    flip_horizontal: bool = True,
) -> int:
    """Run the interactive HSV trackbar calibration window."""
    init_vals = initial_trackbar_values(color)
    current_range = build_hsv_range_from_trackbars(*init_vals)

    source: int | str = video_path if video_path is not None else camera_index
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        print(f"Error: Could not open video source ({source}).", file=sys.stderr)
        return 1

    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
    h_lo, h_hi, s_lo, s_hi, v_lo, v_hi = init_vals
    cv2.createTrackbar(TRACKBAR_H_MIN, WINDOW_NAME, h_lo, 179, _noop)
    cv2.createTrackbar(TRACKBAR_H_MAX, WINDOW_NAME, h_hi, 179, _noop)
    cv2.createTrackbar(TRACKBAR_S_MIN, WINDOW_NAME, s_lo, 255, _noop)
    cv2.createTrackbar(TRACKBAR_S_MAX, WINDOW_NAME, s_hi, 255, _noop)
    cv2.createTrackbar(TRACKBAR_V_MIN, WINDOW_NAME, v_lo, 255, _noop)
    cv2.createTrackbar(TRACKBAR_V_MAX, WINDOW_NAME, v_hi, 255, _noop)

    try:
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret or frame is None:
                break

            if flip_horizontal:
                frame = np.flip(frame, axis=1).copy()

            current_range = build_hsv_range_from_trackbars(
                cv2.getTrackbarPos(TRACKBAR_H_MIN, WINDOW_NAME),
                cv2.getTrackbarPos(TRACKBAR_H_MAX, WINDOW_NAME),
                cv2.getTrackbarPos(TRACKBAR_S_MIN, WINDOW_NAME),
                cv2.getTrackbarPos(TRACKBAR_S_MAX, WINDOW_NAME),
                cv2.getTrackbarPos(TRACKBAR_V_MIN, WINDOW_NAME),
                cv2.getTrackbarPos(TRACKBAR_V_MAX, WINDOW_NAME),
            )

            mask = create_cloak_mask(frame, [current_range])
            display = compose_tuner_frame(frame, mask, current_range)
            cv2.imshow(WINDOW_NAME, display)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):  # 'q' or Esc
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()

    print(f"Final HSVRange: {format_hsv_range(current_range)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Entry point for CLI execution."""
    args = parse_args(argv)
    return run_tuner(
        color=args.color,
        camera_index=args.camera,
        video_path=args.video,
        flip_horizontal=not args.no_flip,
    )


if __name__ == "__main__":
    raise SystemExit(main())
