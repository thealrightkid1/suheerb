# Motokloz: "Next Ride" test

A 6.4 second vertical test (1080x1920, 30 fps). A sports car launches off a mountain edge, the world turns to glowing wire, the car comes apart and becomes a jet ski while the valley becomes a lake, and it lands with a splash.

Everything is modelled, rendered and synthesised in code. The car and jet ski are generic designs, and the logo is the client's own, unaltered.

| File | What it does |
|---|---|
| `motion.py` | Who is where, when: car, flight, landing, camera, and the two landscapes |
| `car.py`, `ski.py` | The vehicles and the rider |
| `spray.py` | Water, wake and tyre smoke |
| `world.py` | The finished worlds: `A` is the canyon road, `B` is the lake |
| `export.py`, `mesh.py` | The mesh world and the transformation |
| `finish.py` | Haze, glow, change-overs, water on the lens, lettering |
| `sound.py` | The soundtrack |

It shares models, sky and the font with `../motokloz-road`, so keep both folders.

## To make it again

Needs Python 3.13 with `bpy`, `numpy`, `scipy`, `numba`, `shapely`, `scikit-image`, `opencv-python-headless`, `OpenEXR` and `pillow`, plus `ffmpeg`.

    python export.py models
    python world.py A frames .6667 16 0-76
    python world.py B frames .6667 16 103-191
    python mesh.py models frames 59-122
    python finish.py film frames silent.mp4
    python sound.py silent.mp4 next-ride-test.mp4

Frames already on disk are skipped, so a stopped render can be continued. The closing line is in `lettering()` in `finish.py`.
