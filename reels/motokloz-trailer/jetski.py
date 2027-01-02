"""The jet ski from the Next Ride test with the trailer's rider."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from rider import *
import ski as _ski
def build():
    root, B, R, M = _ski.build()
    for o in list(R.children): bpy.data.objects.remove(o)
    rider(R, dict(hip=(.10, .97, .95), knee=(.255, 1.38, .77), foot=(.36, 1.10, .315), shoulder=(.185, 1.45, 1.355), elbow=(.385, 1.55, 1.12), hand=(.315, 1.875, 1.03), head=(0, 1.60, 1.615)), M); return root, B, R, M
if __name__ == "__main__": bpy.ops.wm.read_factory_settings(use_empty=True); build()[0].location = (0, 0, .25); studio(build, [((-3.4, -2.6, 1.5), (0, 1.5, .85)), ((-2.9, 5.6, 1.5), (0, 1.5, .8))], sys.argv[1], "jetski", spp=16)
