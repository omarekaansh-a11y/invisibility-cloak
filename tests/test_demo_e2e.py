"""End-to-end tests using the synthetic demo video generator."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np
import pytest

from cloak_processor import (
    apply_invisibility_effect,
    capture_background,
    create_cloak_mask,
    get_hsv_ranges,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
GENERATE_DEMO_SCRIPT = REPO_ROOT / "scripts" / "generate_demo.py"


@pytest.mark.parametrize("color", ["red", "green", "blue"])
def test_synthetic_demo_end_to_end(tmp_path: Path, color: str) -> None:
    """Generate a synthetic video and verify cloak replacement and foreground preservation."""
    video_path = tmp_path / f"demo_{color}.mp4"
    total_frames = 70
    warmup_frames = 30
    active_start_frame = 35

    subprocess.run(
        [
            sys.executable,
            str(GENERATE_DEMO_SCRIPT),
            "--color",
            color,
            "--output",
            str(video_path),
            "--frames",
            str(total_frames),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert video_path.exists()

    cap = cv2.VideoCapture(str(video_path))
    assert cap.isOpened()

    try:
        background = capture_background(
            cap, warmup_frames=warmup_frames, flip_horizontal=False
        )
        hsv_ranges = get_hsv_ranges(color)

        checked_active_frames = 0
        frame_idx = warmup_frames

        while True:
            ret, frame = cap.read()
            if not ret or frame is None:
                break

            if frame_idx >= active_start_frame:
                mask = create_cloak_mask(frame, hsv_ranges)
                output = apply_invisibility_effect(frame, background, mask)

                # Compute expected horizontal center of the moving figure.
                active_span = max(1, total_frames - active_start_frame - 1)
                progress = min(
                    1.0, max(0.0, (frame_idx - active_start_frame) / active_span)
                )
                cx = int(160 + progress * 320)

                # Cloak interior patch (torso: x in [cx-30, cx+30], y in [235, 315]).
                cloak_mask_patch = mask[235:315, cx - 30 : cx + 30]
                assert np.mean(cloak_mask_patch == 255) > 0.95

                cloak_out_patch = output[235:315, cx - 30 : cx + 30].astype(np.float32)
                cloak_bg_patch = background[235:315, cx - 30 : cx + 30].astype(
                    np.float32
                )
                assert np.mean(np.abs(cloak_out_patch - cloak_bg_patch)) < 10.0

                # Uncloaked head patch (x in [cx-10, cx+10], y in [165, 185]).
                head_mask_patch = mask[165:185, cx - 10 : cx + 10]
                assert np.count_nonzero(head_mask_patch) == 0

                head_out_patch = output[165:185, cx - 10 : cx + 10]
                head_frame_patch = frame[165:185, cx - 10 : cx + 10]
                head_bg_patch = background[165:185, cx - 10 : cx + 10]

                assert np.array_equal(head_out_patch, head_frame_patch)
                assert (
                    np.mean(
                        np.abs(
                            head_out_patch.astype(np.float32)
                            - head_bg_patch.astype(np.float32)
                        )
                    )
                    > 40.0
                )

                checked_active_frames += 1

            frame_idx += 1
    finally:
        cap.release()

    assert checked_active_frames == total_frames - active_start_frame
