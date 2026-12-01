"""CLI and webcam runner for the OpenCV Invisibility Cloak."""

from __future__ import annotations

import argparse
import math
import sys

import cv2
import numpy as np

from cloak_processor import (
    COLOR_PRESETS,
    CloakConfig,
    apply_invisibility_effect,
    capture_background,
    create_cloak_mask,
    get_hsv_ranges,
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Real-time OpenCV Invisibility Cloak using a bright colored cloth."
    )
    parser.add_argument(
        "-c",
        "--color",
        choices=sorted(COLOR_PRESETS),
        default="red",
        help="Cloak color preset to hide (default: red).",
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
        "--ghost",
        action="store_true",
        help="Start with semi-transparent Ghost Mode enabled.",
    )
    parser.add_argument(
        "--alpha",
        type=float,
        default=0.45,
        help="Opacity (0.0-1.0) of the cloak in Ghost Mode (default: 0.45).",
    )
    parser.add_argument(
        "--warmup",
        type=int,
        default=30,
        help="Number of initial frames to capture the empty background (default: 30).",
    )
    parser.add_argument(
        "--no-flip",
        action="store_true",
        help="Disable horizontal mirror flipping.",
    )
    args = parser.parse_args(argv)
    if not math.isfinite(args.alpha) or not (0.0 <= args.alpha <= 1.0):
        parser.error("--alpha must be a finite number between 0.0 and 1.0.")
    if args.warmup < 1:
        parser.error("--warmup must be at least 1.")
    return args


def _draw_hud(frame: np.ndarray, config: CloakConfig, show_mask: bool) -> np.ndarray:
    """Draw a compact status bar on the output window."""
    annotated = frame
    mode_label = f"GHOST({config.ghost_alpha:.2f})" if config.ghost_mode else "INVISIBLE"
    status = (
        f"Color: {config.color.upper()} | Mode: {mode_label} | "
        "[C]olor [M]ode [D]ebug [Space]Recapture [Q]uit"
    )
    cv2.rectangle(annotated, (0, 0), (annotated.shape[1], 30), (20, 20, 20), -1)
    cv2.putText(
        annotated,
        status,
        (10, 20),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (240, 240, 240),
        1,
        cv2.LINE_AA,
    )
    if show_mask:
        cv2.putText(
            annotated,
            "MASK VIEW",
            (10, 52),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 220, 255),
            2,
            cv2.LINE_AA,
        )
    return annotated


def run_cloak(config: CloakConfig, *, camera_index: int = 0, video_path: str | None = None, warmup_frames: int = 30) -> int:
    """Run the interactive invisibility cloak loop."""
    source: int | str = video_path if video_path is not None else camera_index
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        print(f"Error: Could not open video source ({source}).", file=sys.stderr)
        return 1

    color_cycle = sorted(COLOR_PRESETS)
    show_mask = False
    window_name = "Invisibility Cloak"
    fps = cap.get(cv2.CAP_PROP_FPS) if video_path is not None else 0.0
    wait_ms = max(1, int(round(1000.0 / fps))) if fps and math.isfinite(fps) and fps > 0 else 1

    try:
        print("Capturing empty background... Please stay out of the frame.")
        background = capture_background(
            cap,
            warmup_frames=warmup_frames,
            flip_horizontal=config.flip_horizontal,
        )
        print("Background captured! Step into the frame with your cloak.")
        print("Controls: [C] cycle color | [M] toggle Ghost Mode | [D] debug mask | [Space] recapture background | [Q] quit")

        while cap.isOpened():
            ret, frame = cap.read()
            if not ret or frame is None:
                break

            if config.flip_horizontal:
                frame = cv2.flip(frame, 1)

            hsv_ranges = get_hsv_ranges(config.color)
            mask = create_cloak_mask(
                frame,
                hsv_ranges,
                morph_kernel_size=config.morph_kernel_size,
                dilate_iterations=config.dilate_iterations,
            )

            if show_mask:
                display_frame = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
            else:
                display_frame = apply_invisibility_effect(
                    frame,
                    background,
                    mask,
                    ghost_mode=config.ghost_mode,
                    ghost_alpha=config.ghost_alpha,
                )

            cv2.imshow(window_name, _draw_hud(display_frame, config, show_mask))

            key = cv2.waitKey(wait_ms) & 0xFF
            key_char = chr(key).lower() if key < 256 else ""
            if key == 27 or key_char == "q":  # 'q' or Esc
                break
            if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                break
            if key_char == "c":
                next_idx = (color_cycle.index(config.color) + 1) % len(color_cycle)
                config.color = color_cycle[next_idx]
            elif key_char == "m":
                config.ghost_mode = not config.ghost_mode
            elif key_char == "d":
                show_mask = not show_mask
            elif key == ord(" "):
                print("Recapturing background...")
                try:
                    background = capture_background(
                        cap,
                        warmup_frames=15,
                        flip_horizontal=config.flip_horizontal,
                    )
                except RuntimeError:
                    print("Could not recapture background (end of stream); keeping previous background.")
    finally:
        cap.release()
        cv2.destroyAllWindows()

    return 0


def main(argv: list[str] | None = None) -> int:
    """Entry point for CLI execution."""
    args = parse_args(argv)
    config = CloakConfig(
        color=args.color,
        ghost_mode=args.ghost,
        ghost_alpha=args.alpha,
        flip_horizontal=not args.no_flip,
    )
    return run_cloak(
        config,
        camera_index=args.camera,
        video_path=args.video,
        warmup_frames=args.warmup,
    )


if __name__ == "__main__":
    raise SystemExit(main())
