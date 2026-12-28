"""spectrotext-lab: exact-arithmetic toy of speech-as-plain-text.

Inspired only by the abstract of arXiv:2612.39974 (SpeechReader).  An
utterance is a tuple of phones; each phone carries duration (ms), pitch
(Hz), loudness (dB) and spectral shape (formants F1/F2, Hz) as exact
Fractions.  "SpectroText" is the plain-text rendering of those numbers
after quantisation to a grid; edits are text-level operations on the
quantised lines; a toy decoder smooths the pitch contour and classifies
phones back from measurements.  Everything is enumerated exactly --
no sampling, no floats except where a logarithm (cents) is unavoidable
and flagged as such.
"""

from fractions import Fraction
from itertools import product

F = Fraction

# Canonical phone inventory: name -> (duration ms, pitch Hz, loudness dB,
# F1 Hz, F2 Hz).  Vowel-like phones differ mainly in formants; fricative
# /s/ and nasal /m/ differ in loudness/duration; silence is its own phone.
PHONES = {
    "a": (F(120), F(140), F(-12), F(730), F(1090)),
    "e": (F(110), F(145), F(-14), F(530), F(1840)),
    "i": (F(100), F(150), F(-16), F(270), F(2290)),
    "o": (F(120), F(135), F(-13), F(570), F(840)),
    "u": (F(110), F(130), F(-15), F(300), F(870)),
    "s": (F(140), F(0), F(-20), F(0), F(6000)),
    "m": (F(90), F(120), F(-18), F(250), F(1000)),
    "_": (F(80), F(0), F(-60), F(0), F(0)),
}
FIELDS = ("dur", "pitch", "loud", "f1", "f2")
# Normalisation scales for nearest-centroid phone recovery.
SCALES = (F(50), F(50), F(10), F(300), F(600))

# Default SpectroText grid steps per field (physical units, as in paper).
GRID = (F(10), F(5), F(1), F(50), F(50))


def quantise(x, step):
    """Round half up to a multiple of step (exact)."""
    q = x / step
    n = q.numerator // q.denominator
    if q - n >= F(1, 2):
        n += 1
    return n * step


def encode(utterance, grid=GRID):
    """Utterance = tuple of (phone, values tuple).  Returns text lines."""
    lines = []
    for phone, vals in utterance:
        q = [quantise(v, g) for v, g in zip(vals, grid)]
        lines.append((phone, tuple(q)))
    return tuple(lines)


def render(lines):
    """Plain-text SpectroText: one line per phone."""
    out = []
    for phone, vals in lines:
        nums = " ".join(str(int(v)) if v.denominator == 1 else str(float(v))
                        for v in vals)
        out.append(f"{phone} {nums}")
    return "\n".join(out)


def parse(text):
    """Parse SpectroText back; raise ValueError on any syntax violation."""
    lines = []
    for raw in text.strip().splitlines():
        parts = raw.split()
        if len(parts) != 6:
            raise ValueError(f"expected 6 fields: {raw!r}")
        phone = parts[0]
        if phone not in PHONES:
            raise ValueError(f"unknown phone: {phone!r}")
        vals = tuple(F(p) for p in parts[1:])
        dur, pitch, loud, f1, f2 = vals
        if dur <= 0 or pitch < 0 or loud > 0 or f1 < 0 or f2 < 0:
            raise ValueError(f"out of range: {raw!r}")
        if pitch == 0 and phone not in ("s", "_"):
            raise ValueError(f"voiced phone with zero pitch: {raw!r}")
        lines.append((phone, vals))
    return tuple(lines)


def make_utterance(phones, pitch_scale=F(1), dur_scale=F(1),
                   loud_shift=F(0), jitter=None):
    """Build an utterance from phone names with speaker-level transforms
    and optional per-phone jitter multipliers (tuple of Fractions)."""
    out = []
    for i, p in enumerate(phones):
        dur, pitch, loud, f1, f2 = PHONES[p]
        j = jitter[i] if jitter else F(1)
        out.append((p, (dur * dur_scale * j, pitch * pitch_scale * j,
                        loud + loud_shift, f1 * j, f2 * j)))
    return tuple(out)


# ---------------------------------------------------------------- edits
def edit_pitch(lines, factor, idx=None):
    return tuple(
        (p, (v[0], quantise(v[1] * factor, GRID[1]), v[2], v[3], v[4]))
        if idx is None or i in idx else (p, v)
        for i, (p, v) in enumerate(lines))


def edit_duration(lines, factor, idx=None):
    return tuple(
        (p, (quantise(v[0] * factor, GRID[0]), v[1], v[2], v[3], v[4]))
        if idx is None or i in idx else (p, v)
        for i, (p, v) in enumerate(lines))


def edit_loudness(lines, delta, idx=None):
    return tuple(
        (p, (v[0], v[1], v[2] + delta, v[3], v[4]))
        if idx is None or i in idx else (p, v)
        for i, (p, v) in enumerate(lines))


def edit_replace(lines, i, phone):
    """Replace phone identity, keeping the line's prosody (pitch/dur/loud)
    but taking the new phone's formants -- the compositional-edit trap:
    a text LLM that only swaps the symbol leaves stale formants."""
    p, v = lines[i]
    canon = PHONES[phone]
    new = (phone, (v[0], v[1], v[2], canon[3], canon[4]))
    return lines[:i] + (new,) + lines[i + 1:]


def edit_replace_symbol_only(lines, i, phone):
    p, v = lines[i]
    return lines[:i] + ((phone, v),) + lines[i + 1:]


# ------------------------------------------------------------- decoder
def decode_pitch_contour(lines, samples_per_phone=4):
    """Toy decoder: linear interpolation of pitch across phone centres,
    sampled uniformly.  Returns tuple of exact Fractions (Hz)."""
    centres = []
    t = F(0)
    for p, v in lines:
        centres.append((t + v[0] / 2, v[1]))
        t += v[0]
    total = t
    out = []
    n = samples_per_phone * len(lines)
    for k in range(n):
        x = total * k / n
        if x <= centres[0][0]:
            out.append(centres[0][1])
        elif x >= centres[-1][0]:
            out.append(centres[-1][1])
        else:
            for (x0, y0), (x1, y1) in zip(centres, centres[1:]):
                if x0 <= x <= x1:
                    out.append(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
                    break
    return tuple(out)


def recover_phone(vals, fields=(0, 1, 2, 3, 4)):
    """Nearest canonical centroid in normalised space over given fields.
    Ties broken by inventory order; returns (phone, distance)."""
    best, best_d = None, None
    for name, canon in PHONES.items():
        d = sum(((vals[i] - canon[i]) / SCALES[i]) ** 2 for i in fields)
        if best_d is None or d < best_d:
            best, best_d = name, d
    return best, best_d


# -------------------------------------------------------------- census
def quantisation_census(step, lo, hi, denom=4):
    """All true values k/denom in [lo, hi]: error stats + collisions."""
    vals = [F(k, denom) for k in range(int(lo * denom), int(hi * denom) + 1)]
    errs = [abs(quantise(v, step) - v) for v in vals]
    images = {}
    for v in vals:
        images.setdefault(quantise(v, step), []).append(v)
    return {
        "n": len(vals),
        "mean_err": sum(errs) / len(errs),
        "max_err": max(errs),
        "n_images": len(images),
        "max_collision": max(len(g) for g in images.values()),
        "frac_exact": F(sum(1 for e in errs if e == 0), len(errs)),
    }


def recovery_census(fields, jitter_steps=(F(4, 5), F(9, 10), F(1),
                                           F(11, 10), F(6, 5)),
                    grid=GRID):
    """Every phone x jitter multiplier (applied to dur/pitch/formants):
    encode, then recover identity from measurements alone (symbol hidden).
    Returns (correct, total, confusion dict)."""
    correct = total = 0
    confusion = {}
    for phone in PHONES:
        for j in jitter_steps:
            utt = make_utterance([phone], jitter=(j,))
            line = encode(utt, grid)[0]
            got, _ = recover_phone(line[1], fields)
            total += 1
            if got == phone:
                correct += 1
            else:
                confusion[(phone, got)] = confusion.get((phone, got), 0) + 1
    return correct, total, confusion


def text_cost(lines):
    """Characters of rendered SpectroText and speech seconds covered."""
    text = render(lines)
    dur_ms = sum(v[0] for _, v in lines)
    return len(text), dur_ms / 1000


def edit_drift(lines, factor, rounds):
    """Apply pitch edit + requantise repeatedly; compare against one
    exact edit by factor**rounds quantised once.  Returns final lines
    both ways."""
    cur = lines
    for _ in range(rounds):
        cur = edit_pitch(cur, factor)
    once = edit_pitch(lines, factor ** rounds)
    return cur, once
