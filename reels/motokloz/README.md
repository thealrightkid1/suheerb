# Motokloz: "Five Gears"

A 16-second looping vertical reel (1080x1920, 30 fps). Status: picture is a first cut, no sound yet.

The logo's first O is a speedometer with five orange segments. Each gear lights one
segment and turns the specks into another vehicle: car, motorcycle, snowmobile, RV, truck.
Then darkness, two headlights, and the logo.

    pip install numpy scipy numba opencv-python-headless pillow
    python vehicles.py vehicles.npz      # builds the 3D speck models, about 40 s, once
    python render.py video silent.mp4    # about 1 minute
    python render.py stills out 2.0 5.6  # single frames at given seconds

Wording is at the top of `render.py` (`ROWS`, `TAG`, `SUB`, `URL`), next to the timeline.
The vehicles are original generic designs. `logo.png` is from motokloz.com.
Vend Sans is used under the Open Font License (see `fonts/`).
