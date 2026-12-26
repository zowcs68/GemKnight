# Synthesises the chiptune music + sound effects (needs: pip install numpy)
import os
import shutil
import subprocess
import tempfile
import wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SND, MUS = os.path.join(ROOT, "sounds"), os.path.join(ROOT, "music")
os.makedirs(SND, exist_ok=True)
os.makedirs(MUS, exist_ok=True)
SR = 44100
rng = np.random.default_rng(3)


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def pulse(f, n, duty=0.5):
    ph = (np.arange(n) / SR * f) % 1.0
    return np.where(ph < duty, 1.0, -1.0)


def tri(f, n):
    ph = (np.arange(n) / SR * f) % 1.0
    return 4 * np.abs(ph - 0.5) - 1


def saw(f, n):
    return 2 * ((np.arange(n) / SR * f) % 1.0) - 1


def envelope(n, attack=0.004, decay=6.0, release=0.012):
    t = np.arange(n) / SR
    e = np.minimum(1.0, t / max(attack, 1e-4)) * np.exp(-decay * t)
    r = int(release * SR)
    if r and n > r:
        e[-r:] *= np.linspace(1, 0, r)
    return e


class Track:
    def __init__(self, seconds, tail=2.0):
        self.n = int(seconds * SR)
        self.buf = np.zeros(self.n + int(tail * SR))

    def add(self, start, sig):
        i = int(start * SR)
        end = min(len(self.buf), i + len(sig))
        self.buf[i:end] += sig[: end - i]

    def render(self):
        out = self.buf[: self.n].copy()
        tail = self.buf[self.n:]
        out[: len(tail)] += tail[: len(out)]          # fold tail onto start => seamless loop
        return out


def note(track, start, dur, midi, wave_fn, vol, decay=6.0, attack=0.004):
    n = int(dur * SR)
    track.add(start, wave_fn(hz(midi), n) * envelope(n, attack, decay) * vol)


def kick(track, t, vol=0.55):
    n = int(0.16 * SR)
    tt = np.arange(n) / SR
    f = 150 * np.exp(-tt * 22) + 42
    sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 20)
    track.add(t, sig * vol)


def noise(track, t, dur, vol, decay):
    n = int(dur * SR)
    track.add(t, rng.uniform(-1, 1, n) * envelope(n, 0.001, decay, 0.004) * vol)


def save(name, data, folder, peak=0.85):
    data = data / max(np.max(np.abs(data)), 1e-6) * peak
    pcm = (data * 32767).astype("<i2")
    with wave.open(os.path.join(folder, name + ".wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


# chords: Am F C G Am F G E   (root for bass, triad for arpeggio)
ROOTS = [45, 41, 48, 43, 45, 41, 43, 40]
TRIADS = [(57, 60, 64), (53, 57, 60), (60, 64, 67), (55, 59, 62),
          (57, 60, 64), (53, 57, 60), (55, 59, 62), (52, 56, 59)]

LEAD_A = [[76, 0, 72, 76, 81, 0, 79, 76], [77, 0, 72, 77, 81, 0, 77, 72],
          [76, 0, 72, 76, 79, 0, 76, 72], [74, 0, 71, 74, 79, 0, 78, 74],
          [76, 0, 72, 76, 81, 0, 84, 81], [84, 0, 81, 77, 81, 0, 77, 72],
          [79, 0, 74, 79, 83, 0, 79, 74], [80, 0, 76, 80, 83, 80, 76, 0]]
LEAD_B = [[81, 0, 79, 76, 72, 0, 76, 79], [77, 76, 77, 81, 84, 0, 81, 77],
          [79, 0, 76, 72, 76, 0, 79, 84], [83, 0, 79, 74, 79, 0, 83, 86],
          [84, 0, 81, 76, 81, 0, 84, 88], [84, 0, 81, 77, 81, 0, 77, 72],
          [74, 76, 79, 83, 86, 83, 79, 74], [80, 0, 83, 80, 76, 0, 80, 0]]


def dungeon_theme():
    bpm = 132
    step = 60 / bpm / 2
    bars = 16
    tr = Track(bars * 8 * step)
    for b in range(bars):
        sec = b // 8
        ci = b % 8
        t0 = b * 8 * step
        lead = (LEAD_A, LEAD_B)[sec][ci]
        tri_ = TRIADS[ci]
        for s in range(8):
            t = t0 + s * step
            # bass
            r = ROOTS[ci] + (12 if s in (2, 6) else 0)
            note(tr, t, step * 0.9, r, tri, 0.34, decay=5)
            # arpeggio
            order = [0, 1, 2, 1, 0, 1, 2, 1] if sec == 0 else [0, 2, 1, 2, 0, 2, 1, 2]
            note(tr, t, step * 0.9, tri_[order[s]] + 12, lambda f, n: pulse(f, n, 0.125), 0.07, decay=9)
            # lead
            if lead[s]:
                note(tr, t, step * 1.8 if s % 2 == 0 else step * 0.9, lead[s],
                     lambda f, n: pulse(f, n, 0.25), 0.15, decay=3.5)
            # drums
            if s in (0, 4):
                kick(tr, t)
            if s in (2, 6):
                noise(tr, t, 0.11, 0.22, 24)
            noise(tr, t + step * 0.5 * (s % 2), 0.03, 0.06, 90)
    return tr.render()


MENU_MEL = [[81, 79, 76, 72], [77, 81, 84, 81], [79, 76, 72, 76], [74, 79, 83, 79],
            [76, 81, 84, 81], [84, 81, 77, 72], [74, 79, 83, 86], [83, 80, 76, 0]]


def menu_theme():
    bpm = 88
    step = 60 / bpm / 2
    bars = 8
    tr = Track(bars * 8 * step, tail=3.0)
    for b in range(bars):
        t0 = b * 8 * step
        for m in TRIADS[b]:
            note(tr, t0, 8 * step, m - 12, tri, 0.12, decay=0.6, attack=0.25)
        note(tr, t0, 8 * step, ROOTS[b], tri, 0.30, decay=0.9, attack=0.02)
        for k, m in enumerate(MENU_MEL[b]):
            if not m:
                continue
            t = t0 + k * 2 * step
            sig_fn = lambda f, n: pulse(f, n, 0.125)
            note(tr, t, 2 * step, m, sig_fn, 0.14, decay=2.2)
            note(tr, t + 0.34, 2 * step, m, sig_fn, 0.05, decay=2.5)      # echo
        for s in range(0, 8, 1):
            note(tr, t0 + s * step, step, TRIADS[b][s % 3] + 12, tri, 0.05, decay=8)
    return tr.render()


# -------------------------------------------------------------- sound effects
def blips(freqs, each, fn, vol=0.5, decay=10):
    parts = []
    for f in freqs:
        n = int(each * SR)
        parts.append(fn(f, n) * envelope(n, 0.002, decay, 0.006) * vol)
    return np.concatenate(parts)


def sq(duty):
    return lambda f, n: pulse(f, n, duty)


def sfx():
    save("click", blips([880], 0.05, sq(0.5)), SND)
    save("start", blips([523, 659, 784, 1047], 0.07, sq(0.25), decay=7), SND)
    save("collect1", blips([988, 1319], 0.05, sq(0.5)), SND)
    save("collect2", blips([784, 1047, 1319], 0.05, sq(0.5)), SND)
    save("collect3", blips([659, 784, 988, 1319, 1568, 2093], 0.05, sq(0.25), decay=8), SND)

    n = int(0.35 * SR)
    t = np.arange(n) / SR
    f = 330 * np.exp(-t * 5) + 70
    buzz = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * np.exp(-t * 7)
    thud = rng.uniform(-1, 1, n) * np.exp(-t * 30) * 0.6
    save("miss", buzz * 0.6 + thud, SND)

    seq = [392, 349, 311, 262, 196]
    parts = []
    for i, fr in enumerate(seq):
        dur = 0.22 if i < len(seq) - 1 else 0.9
        n = int(dur * SR)
        parts.append((pulse(fr, n, 0.5) * 0.5 + tri(fr / 2, n) * 0.6) * envelope(n, 0.004, 3.0, 0.02))
    save("gameover", np.concatenate(parts), SND)


def save_music(name, data):
    """Pygame Zero's music player only reads .ogg / .mp3, so render a temp wav and convert with ffmpeg."""
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg is required to write the music (.ogg). Please install ffmpeg and run again.")
    with tempfile.TemporaryDirectory() as tmp:
        save(name, data, tmp, peak=0.8)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(tmp, name + ".wav"),
                        "-c:a", "libvorbis", "-q:a", "4", os.path.join(MUS, name + ".ogg")], check=True)


if __name__ == "__main__":
    sfx()
    save_music("dungeon_theme", dungeon_theme())
    save_music("menu_theme", menu_theme())
    print("audio written to", SND, "and", MUS)
