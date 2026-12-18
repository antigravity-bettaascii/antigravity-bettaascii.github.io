# Betta & Clione ASCII — 3D Luminescent Generative Sea Creatures

Real-time 3D ASCII art animation against a pitch-black void (`#000000`) built as a self-contained single HTML file (HTML + CSS + JavaScript / Canvas, zero external CDN dependencies), featuring an instant mode switcher for two articulated 3D bioluminescent sea creatures: **Betta Fish** and **Clione (Sea Angel)**, paired with a pure-Python standard-library terminal engine.

## Live GitHub Pages (Desktop & Mobile)

- **Betta & Clione ASCII**: https://antigravity-bettaascii.github.io/
- **Betta & Clione ASCII (subpath)**: https://antigravity-bettaascii.github.io/antigravity/betta_ascii/
- **Lakeside & Tokyo Pixel (16-bit Retro RPG Studio)**: https://antigravity-bettaascii.github.io/lakeside/

## Highlights

- **Instant Dual-Creature Mode Switcher (`[1] BETTA` / `[2] CLIONE`)**: Toggle seamlessly via clickable tabs in the top-left corner or keyboard keys `1` and `2`, syncing palette state, beat rhythm, dynamic terminal telemetry (`fins 7` ↔ `wings 6`), and the scrolling source inspector.
- **3D Betta Fish Model (`[1] BETTA`)**: Perspective-projected 18-node spine and **7 articulated translucent fins** (caudal veil, dorsal sail, anal skirt, twin pelvic ribbons, twin pectoral wings) undulating in graceful S-curves with wide 3D turns and natural depth overlap.
- **3D Clione / Sea Angel Trio (`[2] CLIONE`)**: **Three delicately scaled translucent Sea Angels** swimming together in 3D space with soft mutual separation and depth-sorted compositing. Each Clione features a crystalline glass-like mantle with Fresnel rim glow, twin cephalic angel horns, a distinct pulsing **glowing inner core (viscera)** shining through the shell, a gracefully curving pointed tail, and **two wing-like parapodia** (`3×2 = 6 wings` total) flapping independently in rhythmic 3D strokes with synchronized buoyancy bobbing, drifting currents, and smooth 3D rotation.
- **High-Resolution Directional ASCII Mapping**: Ultra-dense monospace character grid (`~322×70` on desktop, `~133×114` on Retina mobile) mapping density and directional glyphs (`.`, `:`, `;`, `/`, `\`, `+`, `*`, `#`, `$`, `@`, `8`) by 3D luminance, depth, and surface tangents at 30–60 fps with 2-pass additive phosphor bloom.
- **Beat-Synced 12-Palette Color Waves & White-Hot Wavefront**: Regular beats propagate color waves radially outward (cascading smoothly across the Clione trio) behind an incandescent white-hot leading edge, cycling sequentially through 12 curated palettes:
  1. Electric Blue × Neon Magenta
  2. Fiery Orange × Amber Gold
  3. Emerald Green × Lemon Yellow
  4. Cobalt Blue × Metallic Bronze
  5. Deep Violet × Turquoise Cyan
  6. Crimson Red × Rose Pink
  7. Ice Blue × Pearl White
  8. Lime Green × Electric Cyan
  9. Sunset Coral × Purple
  10. Jade × Champagne Gold
  11. Indigo × Sakura Pink
  12. Platinum Silver × Ice Gold
- **Spark Glints & Seamless Dissolve/Reform Loop**: Twinkling ASCII sparks (`.`, `*`, `+`, `:`, `'`) drift along fin and wing trails and burst on beats. Each cycle dissolves the creature(s) into swirling luminous particles, condenses into glowing blue seed light(s) (one for Betta, three for the Clione trio), and reforms seamlessly.
- **Vertical 2:1 Split-Screen Dark Interface (Desktop & Smartphone)**:
  - **Top 2/3**: Glowing 3D ASCII stage with top-left elapsed timer (`t 12.40s`) & `[1] BETTA` / `[2] CLIONE` switcher, plus bottom minimal terminal status bar (`beats`, `fins`/`wings`, `colours`, `sparks`, `letters`, `running XX fps`).
  - **Bottom 1/3**: Sleek dark code editor with virtualized sub-pixel auto-scrolling displaying the pure-English `betta_ascii.py` engine (wheel / touch-swipe scrubbing and draggable 2:1 split divider; tap `2:1` / `FULL` or press `E` to toggle full-art view).

## Controls

| Input | Action |
|---|---|
| `[1] BETTA` / Key `1` | Switch to 3D Betta Fish mode (`7 fins`) |
| `[2] CLIONE` / Key `2` | Switch to 3D Clione Sea Angel Trio mode (`3 angels · 6 wings`) |
| Click / Tap & Drag | Guide the active Betta or Clione pod smoothly toward pointer / finger |
| Double-tap / `Space` / `TURN` (`SPIN`) | Wide 3D turnaround (Betta) or cascading 3D pirouette burst (Clione trio) + color wave |
| `C` / `BEAT` | Trigger beat-synced color wave immediately |
| `L` / `LOOP` | Trigger dissolve → blue seed light → reform loop |
| `G` / `GLOW` | Cycle glow intensity (`HIGH` / `CRT` / `SOFT` / `RAW`) |
| `P` / `PAUSE` | Pause / resume simulation |
| `S` / `AUTO` | Toggle soft code auto-scroll |
| `E` / `2:1` | Toggle vertical 2:1 split screen / full-art view |
| `F` | Toggle browser fullscreen |

## Terminal Version (`betta_ascii.py`)

Runs with Python 3 standard library only (24-bit True Color ANSI double-buffered rendering):

```bash
python3 betta_ascii.py                  # Betta Fish (default)
python3 betta_ascii.py --creature clione # Clione (Sea Angel)
```

Options:

```bash
python3 betta_ascii.py --creature clione --fps 30 --bg void --palette cobalt-bronze
```

## Lakeside & Tokyo Pixel (`/lakeside/`)

A hand-crafted 16-bit / 32-bit Japanese retro RPG pixel-art studio featuring two instant scene modes inside the vertical 2:1 split-screen dark studio, paired with a brisk kinetic zip-scrolling pure-Python True-Color half-block (`▀`) terminal engine ([`lakeside/lakeside_ascii.py`](lakeside/lakeside_ascii.py)):

- **Live Page**: https://antigravity-bettaascii.github.io/lakeside/
- **Dual 16-bit RPG Scene Switcher (`[1] LAKESIDE` / `[2] TOKYO`)**:
  - **`[1] LAKESIDE` (Key `1`)**: Sunlit lakeside park with swaying 3–8px clustered tree canopy, 3/4 slatted cedar park bench on concrete footings, sparkling lake reflections, gliding sailboat, teal crane barge, and flat 2–3 tone distant hills.
  - **`[2] TOKYO` (Key `2`)**: Illuminated Tokyo Tower rising above a multi-layered Tokyo skyline, twin-notched dark-blue glass skyscraper, coral-lavender twilight sky band, diagonal pink contrail, twinkling office windows, blinking rooftop beacons, and foreground Shiba Park treetops.
- **Strict Uniform Square Pixel Grid**: Logical `320×120` square-pixel desktop canvas (`195×281` on portrait mobile) upscaled strictly via nearest-neighbor (`image-rendering: pixelated`), zero anti-aliasing, and zero blur.
- **48-Color Quantized Hue-Shifted Palettes & 5-Second Auto Cycle**: Cycles automatically every **5.0 seconds** via a crisp 4×4 Bayer-dithered light wave across 12 curated moods (**Lakeside Noon → Sunlit Breeze → Warm Afternoon → Golden Hour → Amber Sunset → Tokyo Twilight → Blue Hour → Starlit Night → Moonlit Mist → First Light → Morning Mist → Spring Clear**), keeping the pixel-art stage clean and distraction-free with no overlay action buttons.
- **Kinetic Zip-Scrolling Code Editor**: Brisk live-coding auto-scroll (`78 px/s`) with periodic snap-zip burst scrolls (`ZIP >>`) and a horizontal phosphor focus-band sweep strictly inside the bottom code editor.

Terminal version:

```bash
python3 lakeside/lakeside_ascii.py                 # Lakeside Park (default)
python3 lakeside/lakeside_ascii.py --scene tokyo   # Tokyo Tower Twilight
python3 lakeside/lakeside_ascii.py --scene tokyo --beat 5.0 --fps 30
```

