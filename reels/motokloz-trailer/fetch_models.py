"""Download the openly licensed models listed in CREDITS.md and store each as a .blend for garage.py:  python fetch_models.py DOWNLOADDIR RAWDIR"""
import sys, os, json, gzip, time, urllib.request as u, urllib.error
ID = dict(bike="0897a975845647919728095d117a6255", snowbike="3daf3197a24448a6903d54a96bb4786c", seadoo="d7b3e903d7dc43a694720bd347f4fadf", gmc="6hiH0iyDqXqtdD9wbqSbyLLhKmz", raptor="0b7d0b66fc8d4d06bcb4894f3bb3f05d", helmet="dd5bce9ea5ef408e96858fd0e5c93421"); HF = "https://huggingface.co/datasets/allenai/objaverse/resolve/main/"; CAR = "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/CarConcept/glTF-Binary/CarConcept.glb"
def get(url, path):
    for k in range(8):
        if os.path.exists(path): return path
        try: d = u.urlopen(url, timeout=120).read(); open(path + ".part", "wb").write(d); os.replace(path + ".part", path)
        except urllib.error.HTTPError as e:
            if e.code != 429: raise
            time.sleep(min(int(e.headers.get("Retry-After") or 20), 120))
    return path
if __name__ == "__main__":
    dl, raw = sys.argv[1:3]; [os.makedirs(d, exist_ok=True) for d in (dl, raw)]; idx = json.load(gzip.open(get(HF + "object-paths.json.gz", dl + "/paths.json.gz"))); import bpy
    for n, url in [(n, HF + idx[i]) for n, i in ID.items()] + [("car", CAR)]: p = get(url, f"{dl}/{n}.glb"); bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=p); bpy.ops.wm.save_as_mainfile(filepath=f"{raw}/{n}.blend"); print("STORED", n, flush=True)
