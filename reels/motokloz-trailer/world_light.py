"""Sun strength, colour and direction for each place."""
import math, numpy as np, story as S
SUN = dict(bike=(7.4, (1, .66, .36)), car=(7.6, (1, .86, .68)), sled=(7.8, (1, .90, .76)), ski=(7.8, (1, .79, .54)), truck=(7.6, (1, .76, .48)), rv=(6.0, (1, .50, .22)))
ANGLE = dict(bike=(8, 21), car=(52, 24), sled=(-40, 34), ski=(40, 24), truck=(-34, 36), rv=(0, 16))      # sun: degrees right of the first direction of travel, and height
def sunlight(kind):
    az, el = ANGLE[kind]; a, e = -math.radians(az), math.radians(el)
    if kind == "rv": u = S.LK * .8 + S.UP * .6; a = math.atan2(-u[0], u[1])      # low over the lake
    return np.array([-math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)])
