"""contact sheet:  python sheet.py DIR fmt out.jpg cols width frames..."""
import sys, cv2, numpy as np
d, f, o, c, w = sys.argv[1:6]; c, w = int(c), int(w); I = []
for i in sys.argv[6:]:
    a = cv2.imread(f"{d}/{f}_{int(i):04d}.jpg"); a = a[92:628] if f == "wide" else a; a = cv2.resize(a, (w, int(a.shape[0] * w / a.shape[1])), interpolation=cv2.INTER_AREA); cv2.putText(a, str(i), (6, 18), 0, .5, (0, 255, 255), 1); I.append(a)
while len(I) % c: I.append(I[0] * 0)
cv2.imwrite(o, np.vstack([np.hstack(I[k:k + c]) for k in range(0, len(I), c)]))
