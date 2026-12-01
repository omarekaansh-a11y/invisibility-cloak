"""Generate a synthetic demo video for testing the invisibility cloak pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

import cv2
import numpy as np

CLOAK_BGR_COLORS: dict[str, tuple[int, int, int]] = {
    "red": (0, 0, 235),
    "green": (0, 235, 0),
    "blue": (235, 0, 0),
}

BACKGROUND_WARMUP_FRAMES = 35
FRAME_WIDTH = 640
FRAME_HEIGHT = 480
FPS = 30.0


def _create_room_background(width: int = FRAME_WIDTH, height: int = FRAME_HEIGHT) -> np.ndarray:
    """Create a neutral-toned empty room background with simple furniture shapes."""
    bg = np.zeros((height, width, 3), dtype=np.uint8)

    # Neutral wall and floor (low saturation so they never match cloak HSV presets).
    bg[:340, :] = (210, 205, 198)
    bg[340:, :] = (155, 150, 145)
    cv2.line(bg, (0, 340), (width, 340), (120, 115, 110), 3)

    # Window on the left wall.
    cv2.rectangle(bg, (60, 80), (190, 210), (125, 120, 115), thickness=-1)
    cv2.rectangle(bg, (68, 88), (182, 202), (225, 220, 210), thickness=-1)
    cv2.line(bg, (125, 88), (125, 202), (125, 120, 115), 3)
    cv2.line(bg, (68, 145), (182, 145), (125, 120, 115), 3)

    # Framed wall art in the center.
    cv2.rectangle(bg, (280, 90), (360, 170), (130, 125, 120), thickness=-1)
    cv2.rectangle(bg, (290, 100), (350, 160), (185, 180, 175), thickness=-1)

    # Table/cabinet on the right.
    cv2.rectangle(bg, (430, 275), (580, 310), (135, 130, 125), thickness=-1)
    cv2.rectangle(bg, (445, 310), (465, 395), (115, 110, 105), thickness=-1)
    cv2.rectangle(bg, (545, 310), (565, 395), (115, 110, 105), thickness=-1)

    return bg


def _draw_foreground_with_cloak(
    background: np.ndarray,
    frame_idx: int,
    total_frames: int,
    cloak_bgr: tuple[int, int, int],
) -> np.ndarray:
    """Draw a moving figure partially covered by a bright colored cloak."""
    frame = background.copy()
    active_span = max(1, total_frames - BACKGROUND_WARMUP_FRAMES - 1)
    progress = min(1.0, max(0.0, (frame_idx - BACKGROUND_WARMUP_FRAMES) / active_span))
    cx = int(160 + progress * 320)

    # Uncloaked head above the cloak.
    cv2.circle(frame, (cx, 175), 28, (50, 50, 55), thickness=-1)

    # Uncloaked legs below the cloak.
    cv2.rectangle(frame, (cx - 28, 345), (cx - 8, 405), (50, 50, 55), thickness=-1)
    cv2.rectangle(frame, (cx + 8, 345), (cx + 28, 405), (50, 50, 55), thickness=-1)

    # Bright colored cloak covering the torso.
    cv2.rectangle(frame, (cx - 50, 210), (cx + 50, 345), cloak_bgr, thickness=-1)

    return frame


def generate_demo_video(
    output_path: str | Path = "demo_cloak.mp4",
    *,
    color: str = "red",
    frames: int = 90,
) -> Path:
    """Generate a synthetic MP4 demo video and return its path."""
    color_key = color.strip().lower()
    if color_key not in CLOAK_BGR_COLORS:
        supported = ", ".join(sorted(CLOAK_BGR_COLORS))
        raise ValueError(f"Unsupported color '{color}'. Choose from: {supported}")
    if frames < 1:
        raise ValueError("frames must be at least 1.")

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out_path), fourcc, FPS, (FRAME_WIDTH, FRAME_HEIGHT))
    if not writer.isOpened():
        raise RuntimeError(f"Failed to open VideoWriter for '{out_path}'.")

    background = _create_room_background(FRAME_WIDTH, FRAME_HEIGHT)
    cloak_bgr = CLOAK_BGR_COLORS[color_key]

    try:
        for idx in range(frames):
            if idx < BACKGROUND_WARMUP_FRAMES:
                frame = background
            else:
                frame = _draw_foreground_with_cloak(background, idx, frames, cloak_bgr)
            writer.write(frame)
    finally:
        writer.release()

    return out_path


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the synthetic demo video generator."""
    parser = argparse.ArgumentParser(
        description="Generate a synthetic invisibility cloak demo video."
    )
    parser.add_argument(
        "--color",
        choices=("red", "green", "blue"),
        default="red",
        help="Cloak color to render (default: red).",
    )
    parser.add_argument(
        "--output",
        default="demo_cloak.mp4",
        help="Output video file path (default: demo_cloak.mp4).",
    )
    parser.add_argument(
        "--frames",
        type=int,
        default=90,
        help="Total number of frames to generate (default: 90).",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    args = parse_args(argv)
    out_path = generate_demo_video(
        output_path=args.output,
        color=args.color,
        frames=args.frames,
    )
    print(f"Generated synthetic demo video: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
