# OpenCV Invisibility Cloak (Harry Potter Style)

An interactive computer vision application built with Python and OpenCV that lets you "disappear" behind a solid bright cloth (red, green, or blue) in real time using your webcam.

---

## How It Works (The Intuition)

The "invisibility" effect is a classic **chroma-key / background-replacement** trick—just like a weather presenter's green screen, except instead of replacing the cloth with a weather map, we replace it with a saved photo of your empty room:

1. **Memorize the Empty Room (`Background`)**: Before you step in front of the camera, the script records a short warm-up (~30 frames) and saves a clean snapshot of the empty background.
2. **Spot the Cloak (`HSV Masking`)**: Every new webcam frame is converted from **BGR** to **HSV** (Hue, Saturation, Value). HSV separates pure color (*Hue*) from brightness (*Value*), so your red or green cloth is still detected reliably even if shadows fall across it.
3. **Clean Up the Mask (`Morphological Filtering`)**: Tiny specks of camera noise are removed with `MORPH_OPEN`, small gaps inside the cloth are filled with `MORPH_CLOSE`, and `cv2.dilate` slightly expands the edges so no colored fringe remains. The result is a crisp black-and-white stencil (`mask`) where the cloak is **white (`255`)** and everything else is **black (`0`)**.
4. **Cut & Paste (`Bitwise Math`)**:
   - `Frame_cutout = Frame AND (NOT Mask)` — keeps **you and the room**, turning the cloak area into a black void.
   - `Background_cutout = Background AND Mask` — cuts out **only the empty room** in the exact shape of your cloak.
   - `Final = Frame_cutout + Background_cutout` — stitches them together so the empty room shows right where the cloak is!

---

## Project Structure

```text
invisibility-cloak/
├── cloak_processor.py          # Core HSV masking, morphology, and compositing pipeline
├── invisibility_cloak.py       # CLI & interactive webcam runner
├── hsv_tuner.py                # Interactive HSV trackbar calibration tool
├── scripts/
│   └── generate_demo.py        # Synthetic demo video generator (test without a webcam)
├── tests/
│   ├── test_cloak_processor.py # Unit tests for masking, noise removal, and Ghost Mode
│   ├── test_demo_e2e.py        # End-to-end test using generated synthetic demo videos
│   └── test_hsv_tuner.py       # Unit tests for HSV tuner helpers
├── pyproject.toml              # Project metadata & dependencies
├── requirements.txt            # Pip dependencies
└── README.md
```

---

## Setup & Installation

### Using `uv` (Recommended)

```bash
uv venv --python 3.12
uv pip install -e ".[dev]"
```

### Using `pip`

```bash
python -m venv .venv
.venv\Scripts\activate      # Windows
# source .venv/bin/activate # macOS / Linux
pip install -r requirements.txt
```

---

## Usage

1. Point your webcam at a **static background** and step **out of the frame**.
2. Run the script with your chosen cloak color (`red`, `green`, or `blue`):

```bash
# Default: bright red cloth (or use the installed `invisibility-cloak` command)
uv run python invisibility_cloak.py

# Bright green cloth
uv run python invisibility_cloak.py --color green

# Start in semi-transparent Ghost Mode
uv run python invisibility_cloak.py --color red --ghost --alpha 0.45

# Test without a webcam using a synthetic demo video
uv run python scripts/generate_demo.py --color green --output demo_green.mp4
uv run python invisibility_cloak.py --color green --video demo_green.mp4 --no-flip

# Calibrate custom HSV thresholds for your room lighting
uv run python hsv_tuner.py --color red
```

All CLI options: `-c`/`--color {red,green,blue}`, `--camera <index>`, `--video <path>`, `--ghost`, `--alpha <0.0-1.0>`, `--warmup <frames>`, and `--no-flip`.

3. Wait 1–2 seconds for the `"Background captured!"` message in the terminal, then step into the frame holding your cloth.

### Interactive Keyboard Controls

| Key | Action |
| :--- | :--- |
| `C` | Cycle cloak color (`blue` → `green` → `red`) |
| `M` | Toggle **Ghost Mode** (semi-transparent blend) |
| `D` | Toggle **Debug Mask View** (see what the detector sees) |
| `Space` | Re-capture the empty background |
| `Q` / `Esc` | Quit |

---

## Running Tests

```bash
uv run pytest
```

---

## Tips for the Best Illusion

- **Use a solid, matte cloth**: Shiny fabrics reflect white room light, which lowers saturation and can cause holes in the mask.
- **Avoid wearing the cloak color**: If you use `--color red`, avoid red shirts or skin-tone lighting that leans heavily orange/red.
- **Keep the camera still**: Because the background snapshot is static, bumping the webcam will misalign the replacement. Press `Space` to re-capture if the camera moves.
