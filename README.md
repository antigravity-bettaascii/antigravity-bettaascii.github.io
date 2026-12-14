# Betta ASCII — 3D Luminescent Generative Betta Fish

Real-time 3D ASCII art animation of a graceful Halfmoon Betta fish swimming through pitch-black space, built as a self-contained single HTML file (HTML + CSS + JavaScript / Canvas, zero external CDN dependencies) paired with a pure-Python standard-library terminal version.

## Live GitHub Pages (Desktop & Mobile)

- https://antigravity-bettaascii.github.io/
- https://antigravity-bettaascii.github.io/antigravity/betta_ascii/

## Highlights

- **3D Swimming Motion & 7 Articulated Fins**: Real-time 3D perspective projection of an articulated 18-node spine and 7 translucent flowing fins (caudal, dorsal, anal, twin pelvic ribbons, twin pectoral wings) undulating in graceful S-curves with wide 3D turns and reversals.
- **High-Resolution Directional ASCII Mapping**: Ultra-dense monospace character grid (`~322×70` on desktop, `~133×114` on Retina mobile) mapping directional and volumetric glyphs (`.`, `:`, `;`, `/`, `\`, `+`, `*`, `#`, `$`, `@`, `8`) by 3D luminance, depth, and fin-ray tangents with 2-pass additive phosphor bloom.
- **Beat-Synced 12-Palette Color Waves**: Regular beat pulses propagate color waves outward from the gills to every fin tip behind an intensely glowing **white-hot wavefront**, looping sequentially through 12 curated palettes:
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
- **Spark Glints & Seamless Dissolve/Reform Loop**: Twinkling ASCII sparks (`.`, `*`, `+`, `:`, `'`) drift along the 7 fin trails and burst on beats. At the end of each cycle, the Betta dissolves into swirling luminous particles, condenses into a small glowing blue seed light, and seamlessly reforms from the center.
- **Vertical 2:1 Split-Screen Dark Interface (Desktop & Smartphone)**:
  - **Top 2/3**: Animated 3D ASCII Betta stage, top-left glowing elapsed timer (`t 12.40s`), and bottom minimal terminal status bar (`beats`, `fins`, `colours`, `sparks`, `letters`, `running XX fps`).
  - **Bottom 1/3**: Sleek dark code editor with virtualized sub-pixel auto-scrolling displaying the pure-English `betta_ascii.py` source (wheel / touch-swipe scrubbing and draggable 2:1 split divider; tap `2:1` / `FULL` or press `E` to toggle full-art view).

## Controls

| Input | Action |
|---|---|
| Click / Tap & Drag | Guide the Betta smoothly toward pointer / finger |
| Double-tap / `Space` / `TURN` | Trigger wide 3D turnaround & color wave |
| `C` / `BEAT` | Advance beat-synced color wave immediately |
| `L` / `LOOP` | Trigger dissolve → blue seed light → reform loop |
| `G` / `GLOW` | Cycle glow intensity (`HIGH` / `CRT` / `SOFT` / `RAW`) |
| `P` / `PAUSE` | Pause / resume simulation |
| `S` / `AUTO` | Toggle soft code auto-scroll |
| `E` / `2:1` | Toggle vertical 2:1 split screen / full-art view |
| `F` | Toggle browser fullscreen |

## Terminal Version (`betta_ascii.py`)

Runs with Python 3 standard library only (24-bit True Color ANSI double-buffered rendering):

```bash
python3 betta_ascii.py
```

Options:

```bash
python3 betta_ascii.py --fps 30 --bg void
python3 betta_ascii.py --palette cobalt-bronze
```
