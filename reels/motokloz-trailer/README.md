# Motokloz trailer

A one-minute advertising trailer, in widescreen (2.39:1 inside 1280x720) and a phone version (720x1280) with its own camera framing.
Six rides, one continuous run. Every change of vehicle is caused by a hit:

| | Ride | What happens | The jolt |
|---|---|---|---|
| 1 | Motorbike | flat-out lean, then a stoppie with the back end swinging round | the rear wheel slams down |
| 2 | Sports car | burning rubber, mountain road, broadside slide | side-on into the snow bank |
| 3 | Snowmobile | carves, jumps over the lens, runs for the edge | a ski clips a rock on the cliff edge |
| 4 | Jet ski | barrel-rolls in mid-air, dives, splashes, carves, skids | the hull hits the boat ramp |
| 5 | Pickup | climbs out of the water, fishtails, goes up on two wheels | slams back down |
| 6 | Motorhome | one very long slide | brakes hard; the other five burst out of it |

Ending: the five park as the orange segments of the logo, the motorbike draws the lower arc and its headlight becomes the needle.

## Status
Rough cut only: real choreography, cameras, timing and sound design; simple drawing. Title cards ("ONE ROAD.", "EVERY RIDE.", "Find your next ride.") are placeholders until the client approves wording.

## Files
- `story.py` path, skid, jolts, slow motion, every shot and camera (edit the film here; `python story.py` prints the shot list)
- `bike.py`, `sled.py`, `rv.py`, `boat.py` vehicle models (car and jet ski: `../motokloz-next-ride`, pickup: `../motokloz-road`). `boat.py` is not used in the current cut
- `export.py` vehicles -> light triangles; `sets.py` locations and wire world; `fx.py` smoke, snow, water, sparks; `draw.py`, `roughcut.py` the picture; `sound.py` the soundtrack; `sheet.py` contact sheets

## Remake
Needs Python 3.13 with `bpy` 5.2, numpy, scipy, numba, opencv, scikit-image, shapely, Pillow, and ffmpeg. `logo_big.png` is made by `logo_big()` in `../motokloz-road/truck.py`.
```
python export.py MODELS bike car sled ski truck rv
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1        # much faster: one thread per worker
python roughcut.py MODELS FRAMES wide 0:1435        # then phone; about 10 minutes each on 4 cores
python sound.py sound.wav
ffmpeg -framerate 24 -i FRAMES/wide_%04d.jpg -i sound.wav -c:v libx264 -crf 17 -pix_fmt yuv420p -c:a aac -b:a 256k -shortest wide.mp4
```
