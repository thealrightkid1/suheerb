"""
Soundtrack for the "Next Ride" test, synthesised from scratch (no samples, nothing to license).
Cue times come from motion.py and finish.py, so picture and sound cannot drift apart.
  python sound.py silent.mp4 out.mp4        also writes out.wav
"""
import sys, subprocess
import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt
from scipy.ndimage import minimum_filter1d, gaussian_filter1d
import motion as M
SR = 48000; DUR = M.NF / M.FPS; N = int(DUR * SR); t = np.arange(N) / SR; rng = np.random.default_rng(31); TAU = 2 * np.pi
TL, TS, IN, OUT, MO = M.TL, M.TS, M.M_IN, M.M_OUT, M.MORPH; T_END = 4.98
ss = lambda a, b, x: (lambda v: v * v * (3 - 2 * v))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
bp = lambda x, lo, hi, o=2: sosfilt(butter(o, [lo, hi], "bandpass", fs=SR, output="sos"), x)
lp = lambda x, f, o=2: sosfilt(butter(o, f, "lowpass", fs=SR, output="sos"), x)
hp = lambda x, f, o=2: sosfilt(butter(o, f, "highpass", fs=SR, output="sos"), x)
tt = lambda d: np.arange(int(d * SR)) / SR
noise = lambda n: rng.normal(0, 1, n)
unit = lambda x: x / (np.sqrt(np.mean(x ** 2)) + 1e-9)
dry, wet = np.zeros((2, N)), np.zeros((2, N))
def add(x, at, gain=1.0, pan=0.0, w=.25):
    i = int(round(at * SR)); j = max(0, -i); x = x[j:]; i = max(i, 0); x = x[:max(0, N - i)]; a = (np.clip(pan, -1, 1) + 1) * np.pi / 4
    for c, g in ((0, np.cos(a)), (1, np.sin(a))): dry[c, i:i + len(x)] += x * g * gain * 1.414; wet[c, i:i + len(x)] += x * g * gain * 1.414 * w


def engine(rpm, cyl, body, grit):
    """firing pulses, each a little different, through the resonances of an exhaust"""
    ph = np.cumsum(rpm / 120.) / SR; k = np.floor(ph * cyl).astype(int); f = ph * cyl - k; lev = 1 + .16 * rng.normal(0, 1, k.max() + 2); off = np.tile(1 + .22 * np.sin(np.arange(cyl) * 2.4), k.max() // cyl + 2)
    p = np.exp(-f * 7) * np.sin(TAU * f * 1.5) * lev[k] * off[k] + .35 * noise(len(rpm)) * np.exp(-f * 9); y = .55 * lp(p, 260) * 2.2 + sum(g * bp(p, c * .82, c * 1.22) for c, g in body); return np.tanh(grit * unit(y)) / np.tanh(grit)
def sweep(d, f0, f1, width=.55):
    x = tt(d); n = noise(len(x)); c = np.log2(f0) + (np.log2(f1) - np.log2(f0)) * x / d; out = 0 * x
    for lf in np.arange(np.log2(150), np.log2(11000), .5): b = bp(n, 2 ** (lf - .3), 2 ** (lf + .3)); out += b / (b.std() + 1e-9) * np.exp(-((lf - c) / width) ** 2)
    return out / 2.2
def bell(f, d=2.2, b=1.0): x = tt(d); return (np.sin(TAU * f * x) * np.exp(-x / (d * .3)) + .32 * np.sin(TAU * f * 2 * x + .4) * np.exp(-x / (d * .16)) + b * .16 * np.sin(TAU * f * 3.99 * x) * np.exp(-x / .11)) * np.clip(x / .004, 0, 1) * np.clip((d - x) / .1, 0, 1)


def score():
    # ---- the car: hard on the throttle, revs flare as the wheels leave the ground, then time stretches and it sinks away
    rpm = np.interp(t, [0, .35, .95, TL, TL + .22, 1.75, IN[0], IN[1], 7], [4700, 5500, 6700, 7100, 8400, 7500, 6400, 1400, 900]); car = engine(rpm, 6, [(430, 1.5), (900, 1.3), (1750, .9), (3300, .5)], 1.7); shut = np.interp(t, [0, 1.3, IN[0], 2.28, 2.55], [1, .95, .55, .30, 0]); far = lp(car, 900) * .9; k = ss(1.5, 2.25, t); add((car * (1 - k) + far * k) * shut * ss(0, .03, t), 0, .33, .05, .16)
    # ---- tyres: a wavering squeal over a tearing hiss
    f = 1180 + 90 * np.sin(TAU * 5.1 * t) + 60 * np.sin(TAU * 13.7 * t) + 50 * lp(noise(N), 12) / .02 * .02; p = TAU * np.cumsum(f) / SR; sq = np.sin(p + .8 * np.sin(p * 1.01)) + .5 * np.sin(1.51 * p) + .30 * np.sin(2.02 * p + 1); e = (1 - ss(.72, .98, t)) * (.55 + .45 * np.abs(lp(noise(N), 18)) / .03).clip(0, 1.5); add(sq * e * ss(0, .04, t), 0, .050, -.15, .35); add(unit(bp(noise(N), 900, 5200)) * e, 0, .075, -.1, .25)
    for at, g in ((.845, .5), (.93, .30)): x = tt(.35); add(np.tanh(2.2 * np.sin(TAU * np.cumsum(58 + 80 * np.exp(-x / .03)) / SR) * np.exp(-x / .09)) + .25 * bp(noise(len(x)), 300, 2500) * np.exp(-x / .03), at, g * .8, 0, .2)
    x = sweep(1.0, 2600, 420, .8); w = np.linspace(0, 1, len(x)); add(x * np.sin(np.pi * w ** .45) ** 2, TL - .04, .26, .1, .4)
    # ---- falling air
    air = unit(bp(noise(N), 180, 1100)) * (.75 + .25 * np.sin(TAU * .9 * t)); add(air * np.interp(t, [0, TL, TL + .5, IN[0], IN[1], OUT[0], OUT[1], TS - .10, TS - .02], [0, 0, .9, .8, .22, .25, 1.0, .75, 0]), 0, .060, 0, .3)
    # ---- the world turns to wire: a breath in, a deep drop, and a cold glassy chord
    x = sweep(.62, 700, 8000, .7); w = np.linspace(0, 1, len(x)); add(x * w ** 3, IN[0] - .50, .30, 0, .3); x = tt(1.5); add(np.tanh(2 * np.sin(TAU * np.cumsum(34 + 76 * np.exp(-x / .10)) / SR) * np.exp(-x / .40)) * np.clip(x / .003, 0, 1), IN[0] + .06, .62, 0, .15)
    g = ss(IN[0], IN[1], t) * (1 - ss(OUT[0] + .15, TS - .12, t))
    for f, a, p in ((73.42, .9, 0), (146.83, .8, -.3), (220., .6, .35), (293.66, .42, -.55), (329.63, .36, .55), (440., .26, .2), (659.26, .18, -.7), (880.3, .12, .7)): add(sum(np.sin(TAU * f * c * t + 3 * c) for c in (.9985, 1.0017)) * g * (1 + .25 * np.sin(TAU * (5 + f / 300) * t)), 0, .024 * a * 1.5, p, .9)
    scale = np.array([587.33, 659.26, 739.99, 880, 987.77, 1174.66, 1318.5, 1479.98, 1760, 2349.3, 2637])
    for i in range(330):      # strokes leaving the car and landing on the jet ski: little clicks that climb
        u = rng.beta(1.6, 1.3); at = MO[0] + .02 + (MO[1] - MO[0]) * u; f = scale[min(10, int(u * 7 + rng.integers(0, 4)))] * rng.choice([1, 2]); x = tt(.09); add((np.sin(TAU * f * x) * np.exp(-x / .016) + .5 * hp(noise(len(x)), 4500) * np.exp(-x / .003)) * np.clip(x / .0008, 0, 1), at, .030 * rng.uniform(.4, 1.4), rng.uniform(-.85, .85), .55)
    d = MO[1] - MO[0]; x = sweep(d, 260, 5200, .6); w = np.linspace(0, 1, len(x)); add(x * (.25 + .75 * np.sin(TAU * np.cumsum(5 + 15 * w) / SR) ** 2) * w ** 1.4 * ss(1, .93, w), MO[0], .20, 0, .35)
    for k, f in enumerate((293.66, 440., 587.33, 880.)): add(bell(f, 1.5), OUT[0] + .03 * k, .075, -.4 + .27 * k, .7)
    x = sweep(.55, 6500, 500, .8); w = np.linspace(0, 1, len(x)); add(x * (1 - w) ** 1.2 * ss(0, .08, w), OUT[0] - .02, .22, 0, .4)


def water():
    """landing: a chest-deep thump, a wall of water, then the wash and the jet ski pulling away"""
    x = tt(1.9); add(np.tanh(2.8 * np.sin(TAU * np.cumsum(38 + 90 * np.exp(-x / .055)) / SR) * np.exp(-x / .30)) * np.clip(x / .0015, 0, 1), TS, .80, 0, .12); n = noise(len(x)); wall = unit(bp(n, 130, 900)) * np.exp(-x / .20) * 1.2 + unit(bp(n, 700, 4200)) * (np.exp(-x / .30) * .9) + unit(hp(n, 3500)) * np.exp(-x / .45) * .35; add(wall * np.clip(x / .004, 0, 1), TS, .30, 0, .35)
    for p in (-.8, .8): y = unit(bp(noise(len(x)), 1200, 8000)) * np.exp(-((x - .16) / .15) ** 2) + unit(hp(noise(len(x)), 2600)) * np.exp(-x / .6) * ss(.05, .3, x) * .5; add(y, TS, .13, p, .4)
    for _ in range(240):      # drops falling back
        at = TS + .25 + rng.gamma(2.2, .22); x = tt(.05); f = rng.uniform(700, 3800); add(np.sin(TAU * (f + f * 4 * x) * x) * np.exp(-x / .008), at, .020 * rng.uniform(.3, 1.3), rng.uniform(-.9, .9), .4)
    rpm = np.interp(t, [0, TS + .10, TS + .45, TS + .9, 7], [3800, 3800, 6600, 7300, 7700]); y = engine(rpm, 4, [(300, 1.6), (640, 1.2), (1350, .7)], 1.5); y = lp(y, 3200); add(y * ss(TS + .12, TS + .5, t) * (1 - .35 * ss(5.1, 6.4, t)), 0, .17, .15, .15); h = unit(bp(noise(N), 500, 6500)) * (.8 + .2 * np.sin(TAU * 7 * t) * np.sin(TAU * 1.7 * t)); add(h * ss(TS + .1, TS + .6, t) * (1 - .4 * ss(5.1, 6.4, t)), 0, .060, .1, .2)
    # ---- the sign-off: five gauge segments light, the chord opens
    for i, f in enumerate((293.66, 369.99, 440., 587.33, 739.99)): add(bell(f * 2, 1.4, 1.4), T_END + .13 + .09 * i, .072, -.5 + .25 * i, .6)
    x = tt(1.6)
    for f, g, p in ((73.42, 1., 0), (146.83, .9, -.2), (220., .7, .25), (369.99, .5, -.45), (440., .4, .45), (587.33, .3, 0)): y = sum(np.sin(TAU * f * h * c * x) / h ** 1.5 for h in range(1, 7) for c in (.9988, 1.0013)); add(y * (1 - np.exp(-x / .02)) * (.45 + .55 * np.exp(-x / .5)), T_END + .55, .050 * g, p, .6)


def main(vin, vout):
    global dry, wet
    score(); gate = 1 - ss(TS - .13, TS - .035, t); dry *= gate; wet *= 1 - ss(TS - .20, TS - .09, t); a = (dry, wet); dry, wet = np.zeros((2, N)), np.zeros((2, N)); water(); b = (dry, wet); x = tt(2.4); ir = []
    for _ in (0, 1): n = noise(len(x)); i = (lp(n, 900) * 1.5 * np.exp(-x / .55) + bp(n, 900, 3500) * np.exp(-x / .36) + hp(n, 3500) * .5 * np.exp(-x / .18)) * np.clip((x - .010) / .02, 0, 1); ir.append(i / np.sqrt((i ** 2).sum()))
    L = N + len(x); hall = lambda w: np.stack([np.fft.irfft(np.fft.rfft(w[c], L) * np.fft.rfft(ir[c], L), L)[:N] for c in (0, 1)]); A = (a[0] + hall(a[1])) * (1 - ss(TS - .05, TS, t) * .9 * (t < TS)) * np.where(t < TS, 1, np.exp(-(t - TS) / .2) * .3); mix = A + b[0] + hall(b[1]); mix = sosfiltfilt(butter(2, 30, "highpass", fs=SR, output="sos"), mix); mix *= np.clip(t / .006, 0, 1) * (1 - ss(DUR - .42, DUR - .01, t)); ceil = 10 ** (-1.5 / 20)
    def limit(m): pk = np.abs(m).max(0); g = gaussian_filter1d(minimum_filter1d(np.minimum(1, ceil / np.maximum(pk, 1e-9)), 480), 90); return np.clip(m * g, -ceil, ceil)
    gain = .4; wav = vout.rsplit(".", 1)[0] + ".wav"
    for _ in range(6):
        out = limit(mix * gain); subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-", wav], input=(out.T * 32767).round().astype("<i2").tobytes(), check=True); log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", wav, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr; lufs = float(log.split("Integrated loudness:")[1].split("I:")[1].split()[0])
        if abs(lufs + 14) < .3: break
        gain *= 10 ** ((-14 - lufs) / 20)
    print("loudness", lufs, "LUFS"); r = lambda a_, b_: round(20 * np.log10(np.sqrt(np.mean(out[:, int(a_ * SR):int(b_ * SR)] ** 2)) + 1e-9), 1); print("levels dB: drive", r(0, 1.1), "launch", r(1.2, 1.9), "mesh", r(2.5, 3.5), "hush", r(TS - .05, TS - .005), "splash", r(TS, TS + .3), "ride", r(4.9, 5.9), "| peak", round(20 * np.log10(np.abs(out).max()), 1))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vin, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", vout], check=True)


if __name__ == "__main__": main(sys.argv[1], sys.argv[2])
