# Motokloz: "Same truck. Better listing." (road test)

A 7-second vertical test (1080x1920, 30 fps, silent). One Alberta highway, shown first as a
flat toy world, then rolling out into a finished one as the logo's five segments light up.

    uv venv --python 3.13 venv && uv pip install --python venv/bin/python bpy==5.2.6 numpy shapely OpenEXR opencv-python-headless pillow
    venv/bin/python scene.py toy  film .667 8  0-113      # about 4 minutes on 4 cores
    venv/bin/python scene.py real film .667 16 75-209     # about 1 hour; skips frames already done
    venv/bin/python post.py film film out.mp4             # haze, grade, roll-out, lettering
    venv/bin/python post.py still film 209 frame.png      # one finished frame

- `truck.py`  the pickup: an original, generic design, built from panels in code
- `scene.py`  road, lake, trees, mountains, sky, camera; `real()` and `toy()` share the same drive
- `post.py`   timing (`T0`, `T1`) and wording (`lettering`)
- `kit.py`    modelling and shading helpers

Everything is modelled in code: no stock models, photos or textures. `logo.png` is from motokloz.com.
Vend Sans is used under the Open Font License (`LICENSE-Vend-Sans.txt`).
