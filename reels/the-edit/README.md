# The Edit: particle reel

A 16-second looping 9:16 reel (1080x1920, 30 fps). A messy draft drifts, tangles, gets line-edited, goes silent, then the surviving letters burst and settle into the finished page.

## Render it

```
pip install numpy scipy opencv-python-headless numba pillow    # ffmpeg is also needed
python render.py video silent.mp4
python sound.py silent.mp4 the-edit.mp4                        # adds the soundtrack
python render.py stills out 3.5 8.7 12.5                       # single frames, in seconds
```

## Reuse it for another piece

Everything to change is at the top of `render.py`:

- `DRAFT`: the passage, one list per line. `k` = keep, `d` = delete, `i` = insert. Six lines, up to 54 characters each. Word counts on screen are worked out from this.
- `SIGNOFF`: name, role, last line.
- `IVORY`, `CLAY`, `BG`: colours.

Keep essential text between y = 250 and y = 1500. Instagram's own buttons and caption cover the rest.

## Sound

`sound.py` synthesises the whole track, so there are no samples or music to license. It reads its cue times from `render.py`, so if you change the timing or the passage, render the video again and rerun it.
