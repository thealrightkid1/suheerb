# Motokloz trailer

A one-minute advertising trailer, in widescreen (2.39:1 inside 1920x1080) and a phone version (1080x1920) with its own camera framing.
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
The cut (order, timing, cameras) is approved. The final version ray-traces every shot in Blender and adds smoke, haze, water, the blue wire world, titles and grade afterwards. Title cards ("ONE ROAD.", "EVERY RIDE.", "Find your next ride.") are placeholders until the client approves wording.

## Files
- `story.py` path, skid, jolts, slow motion, every shot and camera (edit the film here; `python story.py` prints the shot list)
- `rider.py` the rider everyone shares; `bike.py`, `sled.py`, `rv.py`, `jetski.py`, `pickup.py`, `coupe.py` (new fronts in `fronts.py`) the vehicles; older parts come from `../motokloz-road` and `../motokloz-next-ride`
- `export.py` saves each vehicle as a Blender file and as light triangles
- `world.py`, `world_kit.py`, `world_light.py` the six real places and the ray-traced plates; `render.sh` runs them in stages and can be restarted at any time
- `comp.py` the finished picture: plates + haze, smoke, spray, sparks, wire world, titles, logo, grade
- `sets.py`, `fx.py`, `draw.py`, `roughcut.py` the rough cut, and the effects the finished film reuses; `sound.py` the soundtrack; `sheet.py` contact sheets
- `boat.py` is not used

## Remake
Needs Python 3.13 with `bpy` 5.2, numpy, scipy, numba, opencv, scikit-image, shapely, Pillow, and ffmpeg. `logo_big.png` is made by `logo_big()` in `../motokloz-road/truck.py`.
```
python export.py MODELS bike car sled ski truck rv
./render.sh python MODELS PLATES wide .667 7 1          # then phone; about 13 s a frame on 4 cores, roughly 5 to 7 hours per format
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python comp.py MODELS PLATES FRAMES wide 0:1434          # then phone
python sound.py sound.wav
ffmpeg -framerate 24 -i FRAMES/wide_%04d.png -i sound.wav -c:v libx264 -crf 17 -pix_fmt yuv420p -c:a aac -b:a 256k -shortest wide.mp4
```
`roughcut.py MODELS FRAMES wide 0:1435` still draws the quick version in about 10 minutes, for trying changes to the story.
