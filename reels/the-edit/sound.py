"""
Soundtrack for "The Edit", synthesised from scratch (no samples, nothing to license).
Cue times come from render.py, so picture and sound cannot drift apart.

  python sound.py silent-video.mp4 out.mp4      also writes out.wav

Six voices, one per sentence, wander out of tune while the draft is tangled.
Each edit pulls its voice onto the chord. The hush is true silence. The burst
resolves the chord, and six notes land with the six lines of the page.
"""
import sys, subprocess
import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt
from scipy.ndimage import minimum_filter1d, gaussian_filter1d
import render as R

SR = 48000
N = int(R.T * SR)
t = np.arange(N) / SR
rng = np.random.default_rng(21)
TAU = 2 * np.pi
ss = lambda x: (lambda v: v * v * v * (v * (6 * v - 15) + 10))(np.clip(x, 0, 1))
D2, A2, D3, A3, D4, E4, Fs4, G4, A4, D5, E5, Fs5, A5 = (
    73.42, 110.0, 146.83, 220.0, 293.66, 329.63, 369.99, 392.0, 440.0, 587.33, 659.26, 739.99, 880.0)


class Bus:
    """Stereo loop buffer: anything running past the end wraps to the start."""
    def __init__(s): s.dry, s.wet = np.zeros((2, N)), np.zeros((2, N))
    def add(s, x, at, gain=1.0, pan=0.0, wet=0.3):
        i = (int(round(at * SR)) + np.arange(len(x))) % N
        a = (np.clip(pan, -1, 1) + 1) * np.pi / 4
        for ch, g in ((0, np.cos(a)), (1, np.sin(a))):
            s.dry[ch, i] += x * g * gain * 1.414
            s.wet[ch, i] += x * g * gain * 1.414 * wet


def bp(x, lo, hi, order=2): return sosfilt(butter(order, [lo, hi], "bandpass", fs=SR, output="sos"), x)
def lp(x, f, order=2): return sosfilt(butter(order, f, "lowpass", fs=SR, output="sos"), x)
def hp(x, f, order=2): return sosfilt(butter(order, f, "highpass", fs=SR, output="sos"), x)
def tt(d): return np.arange(int(d * SR)) / SR


def sweep(d, f0, f1, width=0.55):
    """noise whose centre frequency glides f0 -> f1"""
    x = tt(d); n = rng.normal(0, 1, len(x)); out = np.zeros(len(x))
    c = np.log2(f0) + (np.log2(f1) - np.log2(f0)) * x / d
    for lf in np.arange(np.log2(200), np.log2(9500), 0.5):
        b = bp(n, 2 ** (lf - .3), 2 ** (lf + .3)); b /= b.std() + 1e-9
        out += b * np.exp(-((lf - c) / width) ** 2)
    return out / 2.2


def tick(weight=1.0):
    """a soft key press"""
    x = tt(0.07)
    f = rng.uniform(1700, 2700)
    return (0.55 * np.sin(TAU * f * x) * np.exp(-x / .004) + 0.9 * bp(rng.normal(0, 1, len(x)), 1500, 6500) * np.exp(-x / .005)
            + weight * 0.9 * np.sin(TAU * rng.uniform(165, 210) * x) * np.exp(-x / .014)) * np.clip(x / .0006, 0, 1)


def mallet(f, d=2.4, bright=1.0):
    """felted bell"""
    x = tt(d)
    y = np.sin(TAU * f * x) * np.exp(-x / (d * .30)) + .32 * np.sin(TAU * f * 2.0 * x + .4) * np.exp(-x / (d * .16)) \
        + bright * (.16 * np.sin(TAU * f * 3.99 * x) * np.exp(-x / .11) + .05 * np.sin(TAU * f * 9.1 * x) * np.exp(-x / .03))
    return y * np.clip(x / .004, 0, 1) * np.clip((d - x) / .1, 0, 1)


def voice(freq, harm=9, roll=1.35):
    """soft bowed tone following a frequency curve"""
    ph = TAU * np.cumsum(freq) / SR
    return sum(np.sin(h * ph + h * .7) / h ** roll for h in range(1, harm + 1))


def main(vin, vout):
    shots = R.build()[4]
    S = R.build()[3]
    te, tc, th, tb, tl = R.T_EDIT, R.T_COLL, R.T_HUSH, R.T_BURST, R.T_LOOSE
    pre, post = Bus(), Bus()

    # ---- room tone and low drone: whole cycles per loop, so the seam is inaudible
    loopf = lambda f: round(f * R.T) / R.T
    env = 1 - ss((t - tb) / .1) * (1 - ss((t - tl) / 1.05))
    dr = sum(a * np.sin(TAU * loopf(f) * t + p) for f, a, p in
             ((D2, .7, 0), (D2 + .19, .4, 1), (A2, .5, 2), (D3, .5, .5), (D3 - .25, .35, 3), (A3, .38, 1.2), (D4 + .2, .26, 2.2), (A4, .16, .3), (A4 - .3, .12, 1.7)))
    swell = .85 + .15 * np.sin(TAU * 2 * t / R.T)
    for ch in (0, 1): pre.dry[ch] += .030 * dr * env * swell; pre.wet[ch] += .016 * dr * env
    air = np.fft.irfft(np.fft.rfft(rng.normal(0, 1, (2, N))) * np.exp(-((np.log2(np.maximum(np.fft.rfftfreq(N, 1 / SR), 1)) - 9.6) / 1.2) ** 2), N)
    pre.dry += .011 * air / air.std() * env

    # ---- the draft types itself
    txt = " ".join(R.draft_txt); starts = [0] + [i + 1 for i, c in enumerate(txt) if c == " "]
    total = sum(map(len, R.draft_txt)); ends = np.cumsum([len(s) + 1 for s in R.draft_txt])
    for j, i in enumerate(starts):
        line_start = i in ends
        if j % 2 and not line_start: continue
        pre.add(tick(1.5 if line_start else 1), .12 + 1.75 * i / total + rng.uniform(0, .012),
                (.62 if line_start else .42) * rng.uniform(.7, 1.1), rng.uniform(-.35, .35), .25)

    # ---- six voices: tangled, then pulled into tune one edit at a time
    chord = [D3, A3, D4, E4, G4, A4]
    detune = [-1.25, 1.4, -.8, 1.1, -1.45, .9]
    for k in range(6):
        lock = ss((t - te[k] - .2) / .8)
        wob = detune[k] + .55 * np.sin(TAU * (.31 + .07 * k) * t + k) + .25 * np.sin(TAU * (1.3 + .2 * k) * t + 2 * k)
        e = np.clip((t - tc) / (th - tc), 0, 1)
        f = chord[k] * 2 ** ((wob * (1 - lock) + .06 * np.sin(TAU * 4.6 * t + k) * lock) / 12 + 1.0 * e ** 2.5)
        y = voice(f, 11, 1.12)
        a = ss((t - R.T_THREAD - .10 * k) / .9) * (1.0 - .30 * lock) * (1 + 1.7 * e ** 2) * (t < th)
        a *= 1 - (1 - lock) * .35 * (.5 + .5 * np.sin(TAU * (5.5 + 1.1 * k) * t))     # nervous flutter until edited
        pan = .75 * np.sin(np.array([R.spin(x) for x in t[::480]]).repeat(480)[:N] + k * 1.05)
        ang = (pan + 1) * np.pi / 4; g = .100 / (chord[k] / 220) ** .35
        for ch, w in ((0, np.cos(ang)), (1, np.sin(ang))):
            pre.dry[ch] += y * a * w * g; pre.wet[ch] += y * a * w * g * .45
    x = sweep(1.7, 350, 1500, .8); pre.add(x * np.sin(np.pi * np.linspace(0, 1, len(x))) ** 2, R.T_THREAD - .1, .17, 0, .5)

    # ---- pencil strikes, and the cut phrases leaving
    for k in range(6):
        x = tt(.24); g = np.abs(lp(rng.normal(0, 1, len(x)), 95)); g /= g.max()
        n = bp(rng.normal(0, 1, len(x)), 1800, 7000) * (.35 + g) * np.sin(np.pi * np.clip(x / .22, 0, 1)) ** .6
        pre.add(n, te[k], .26, -.25, .15)
    up = {D3: D4, A3: A4, D4: D5, E4: E5, G4: 2 * G4, A4: A5}
    for i, s in enumerate(shots):
        pan = (S[i][2] - R.CX) / 420
        first = i == 0 or shots[i - 1]["line"] != s["line"]
        x = sweep(.5, 500, 2600); w = np.linspace(0, 1, len(x)); pre.add(x * w ** .5 * (1 - w) ** 1.6 * 2, s["t"] - .03, .085, pan, .4)
        f = up[chord[s["line"]]] * (1 if first else 1.5 if s["line"] != 3 else (4 / 3 if i % 2 else 1.5))
        pre.add(mallet(f, 1.8, 1.3), s["t"] + .02, .078 if first else .052, pan, .6)
        for _ in range(9):   # the phrase crumbling to dust
            pre.add(mallet(rng.choice([D5, E5, A5]) * rng.choice([2, 4]), .25, .4), s["t"] + .62 + rng.random() * .35, .007, pan + rng.uniform(-.4, .4), .7)

    # ---- everything drawn into the caret
    d = th - tc; x = sweep(d, 500, 7500, .7); w = np.linspace(0, 1, len(x)); pre.add(x * w ** 2.6, tc, .62, 0, .2)

    # ---- the burst
    x = tt(1.6)
    sub = np.sin(TAU * np.cumsum(46 + 95 * np.exp(-x / .07)) / SR) * np.exp(-x / .42)
    post.add(np.tanh(2.6 * sub) * .75 * np.clip(x / .002, 0, 1), tb, .70, 0, .12)
    x = tt(.8); post.add(bp(rng.normal(0, 1, len(x)), 180, 2600) * np.exp(-x / .13), tb, 1.5, 0, .7)
    for p in (-.7, .7):
        x = tt(2.6); post.add(hp(rng.normal(0, 1, len(x)), 2500) * (np.exp(-x / .05) * .8 + np.exp(-x / .55) * .22), tb, .42, p, .6)
    x = tt(6.9)
    sustain = lambda atk, dec, floor: (1 - np.exp(-x / atk)) * (floor + (1 - floor) * np.exp(-x / dec)) * (1 - ss((x - (tl - tb) + .1) / .75))
    for f, g, p in ((D2, .9, 0), (D3, 1, -.15), (A3, .85, .2), (Fs4, .75, -.45), (A4, .5, .45), (D5, .34, -.6), (E5, .28, .6)):
        y = sum(voice(np.full(len(x), f * c), 10, 1.25 if f > 80 else 1.0) for c in (.9988, 1.0013)) / 2
        y = lp(y, 6500) * 3.0 * np.exp(-x / .32) + lp(y, 1700) * .65
        post.add(y * sustain(.006, .9, .34), tb, .118 * g, p, .55)

    # ---- six lines land on the page, then a few unhurried notes under the sign-off
    for k, f in enumerate((D4, Fs4, A4, D5, E5, A5)):
        post.add(mallet(f, 3.0), tb + .93 + .09 * k, .072 + .006 * k, -.5 + .2 * k, .7)
    for at, f, g in ((11.15, D3, .13), (11.17, A3, .10), (12.05, Fs5, .070), (12.95, D5, .070), (13.85, E5, .080)):
        post.add(mallet(f, 3.0, .7), at, g, rng.uniform(-.3, .3), .8)
    for at in (10.70, 10.86): post.add(tick(1.3), at, .30, -.2, .3)

    # ---- letters lift off again and the loop closes
    for _ in range(34):
        at = tl + .1 + rng.beta(2, 2) * .95
        pre.add(mallet(rng.choice([D5, E5, A5, 2 * D5, 2 * E5]), .5, .3), at, .017 * rng.uniform(.5, 1.3), rng.uniform(-.8, .8), .8)

    # ---- hall: decaying noise, darker as it fades; circular so tails wrap the loop
    x = tt(4.0); ir = np.zeros((2, N))
    for ch in (0, 1):
        n = rng.normal(0, 1, len(x))
        ir[ch, :len(x)] = (lp(n, 900) * 1.5 * np.exp(-x / .75) + bp(n, 900, 3500) * np.exp(-x / .48) + hp(n, 3500) * .5 * np.exp(-x / .22)) * np.clip((x - .012) / .02, 0, 1)
        ir[ch] /= np.sqrt((ir[ch] ** 2).sum())
    hall = lambda w: np.fft.irfft(np.fft.rfft(w) * np.fft.rfft(ir), N)
    gate = np.where(t < 10, 1 - np.clip((t - th + .012) / .012, 0, 1), np.clip((t - tl) / .2, 0, 1))
    a = (pre.dry + 1.0 * hall(pre.wet)) * gate
    opened = np.clip((t - tb + .0005) / .0005, 0, 1) + (t < 2) * np.clip(1 - t / 2, 0, 1)
    b = (post.dry + 1.0 * hall(post.wet)) * opened
    mix = a + b

    # ---- master: rumble out, level to about -15 LUFS, look-ahead limiter at -1.5 dB
    pad = np.concatenate([mix[:, -SR:], mix, mix[:, :SR]], 1)
    mix = sosfiltfilt(butter(2, 30, "highpass", fs=SR, output="sos"), pad)[:, SR:-SR]
    mix[:, (t >= th) & (t < tb)] = 0
    ceil = 10 ** (-1.5 / 20)
    def limit(m):
        pk = np.abs(m).max(0); g = np.minimum(1, ceil / np.maximum(pk, 1e-9))
        g = gaussian_filter1d(minimum_filter1d(g, 480, mode="wrap"), 90, mode="wrap")
        return np.clip(m * g, -ceil, ceil)
    gain = .3
    wav = vout.rsplit(".", 1)[0] + ".wav"
    for _ in range(4):
        out = limit(mix * gain)
        pcm = (out.T * 32767).round().astype("<i2").tobytes()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-", wav], input=pcm, check=True)
        log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", wav, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
        lufs = float(log.split("Integrated loudness:")[1].split("I:")[1].split()[0])
        if abs(lufs + 15) < .25: break
        gain *= 10 ** ((-15 - lufs) / 20)
    print("loudness", lufs, "LUFS")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vin, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", vout], check=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
