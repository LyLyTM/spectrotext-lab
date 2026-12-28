"""12 exact tables for spectrotext-lab. Run: python3 benchmarks/bench.py"""
import math
import sys
from fractions import Fraction as F
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from spectrotext_lab import (  # noqa: E402
    GRID, PHONES, decode_pitch_contour, edit_drift, edit_duration,
    edit_loudness, edit_pitch, edit_replace, edit_replace_symbol_only,
    encode, make_utterance, parse, quantisation_census, quantise,
    recover_phone, recovery_census, render, text_cost,
)

LINES = encode(make_utterance(list("maieousa")))


def table(title):
    print(f"\n== {title} ==")


table("1. SpectroText example (maieousa)")
print(render(LINES))
chars, secs = text_cost(LINES)
print(f"{chars} chars for {float(secs):.2f}s speech = "
      f"{float(chars / secs):.1f} chars/s (~{float(8 * chars / secs):.0f} bit/s at 8 bit/char)")

table("2. Quantisation census per field (true values on 1/4 grid)")
for name, step, lo, hi in [("dur ms", F(10), 40, 240), ("pitch Hz", F(5), 80, 300),
                           ("loud dB", F(1), -40, 0), ("F1 Hz", F(50), 200, 900),
                           ("F2 Hz", F(50), 700, 2500)]:
    c = quantisation_census(step, lo, hi)
    print(f"{name:9s} step={step} mean|err|={float(c['mean_err']):.3f} "
          f"max={c['max_err']} images={c['n_images']}/{c['n']} "
          f"max_collision={c['max_collision']}")

table("3. Pitch grid fineness (cents = float, flagged)")
for step in (F(1), F(5), F(10), F(20)):
    c = quantisation_census(step, 80, 300)
    cents = max(abs(1200 * math.log2(float(quantise(F(k, 4), step)) / (k / 4)))
                for k in range(320, 1201))
    print(f"step={step}Hz mean|err|={float(c['mean_err']):.3f}Hz "
          f"worst={cents:.1f} cents images={c['n_images']}/{c['n']}")
for p in (80, 140, 300):
    true = p + 2.49
    q = float(quantise(F(int(true * 100), 100), F(5)))
    print(f"  5Hz grid at ~{p}Hz: worst {abs(1200 * math.log2(q / true)):.1f} cents")

table("4. Phone recovery from measurements (8 phones x 5 jitters = 40)")
for label, fields in [("all fields", (0, 1, 2, 3, 4)), ("formants only", (3, 4)),
                      ("no pitch", (0, 2, 3, 4)), ("no duration", (1, 2, 3, 4)),
                      ("prosody only", (0, 1, 2)), ("pitch+loud", (1, 2)),
                      ("duration only", (0,))]:
    cor, tot, conf = recovery_census(fields)
    print(f"{label:14s} {cor}/{tot}  confusions={conf}")

table("5. Grid coarseness vs recovery (all fields)")
for label, grid in [("no quantisation", (F(1, 100),) * 5), ("default", GRID),
                    ("2x coarser", (F(20), F(10), F(2), F(100), F(100))),
                    ("4x coarser", (F(40), F(20), F(4), F(200), F(200)))]:
    cor, tot, conf = recovery_census((0, 1, 2, 3, 4), grid=grid)
    print(f"{label:16s} {cor}/{tot}  {conf}")

table("6. Jitter magnitude sweep (3 jitters x 8 phones = 24)")
for js in [(F(19, 20), F(1), F(21, 20)), (F(9, 10), F(1), F(11, 10)),
           (F(4, 5), F(1), F(6, 5)), (F(7, 10), F(1), F(13, 10)),
           (F(3, 5), F(1), F(7, 5))]:
    a = recovery_census((0, 1, 2, 3, 4), jitter_steps=js)
    f = recovery_census((3, 4), jitter_steps=js)
    print(f"jitter {js[0]}..{js[-1]}: all {a[0]}/{a[1]}  formants {f[0]}/{f[1]}")

table("7. Speaker pitch scale: raw vs utterance-normalised recovery")
canon_mean = sum(c[1] for c in PHONES.values() if c[1] > 0) / 6
for ps in (F(1, 2), F(3, 4), F(1), F(3, 2), F(2), F(5, 2)):
    lines = encode(make_utterance(list("maieou"), pitch_scale=ps))
    raw = [recover_phone(v)[0] for _, v in lines]
    voiced = [v[1] for _, v in lines if v[1] > 0]
    mean = sum(voiced) / len(voiced)
    norm = [recover_phone((v[0], v[1] * canon_mean / mean if v[1] else F(0),
                           v[2], v[3], v[4]))[0] for _, v in lines]
    print(f"scale={ps}: raw={''.join(raw)} normalised={''.join(norm)} (true maieou)")

table("8. Compositional replace: symbol-only vs symbol+formants")
ok_sym = ok_full = tot = 0
for i, (p, _) in enumerate(LINES):
    for target in "aeiou":
        if target == p:
            continue
        tot += 1
        ok_sym += recover_phone(edit_replace_symbol_only(LINES, i, target)[i][1])[0] == target
        ok_full += recover_phone(edit_replace(LINES, i, target)[i][1])[0] == target
print(f"{tot} replaces: symbol-only recovers target {ok_sym}/{tot}, "
      f"symbol+formants {ok_full}/{tot}")

table("9. Repeated-edit drift (requantise each round vs quantise once)")
for factor, rounds in [(F(6, 5), 5), (F(11, 10), 10), (F(21, 20), 20), (F(5, 6), 5)]:
    cur, once = edit_drift(LINES, factor, rounds)
    diffs = [int(abs(a[1][1] - b[1][1])) for a, b in zip(cur, once) if a != b]
    print(f"pitch x{factor} x{rounds} rounds: {len(diffs)}/8 lines differ, "
          f"max {max(diffs) if diffs else 0} Hz")
cur = LINES
for _ in range(10):
    cur = edit_loudness(cur, F(1))
print(f"loudness +1dB x10 == +10dB once: {cur == edit_loudness(LINES, F(10))} "
      "(integer grid, additive edit: no drift)")
bad = sum(quantise(quantise(F(p) * F(6, 5), F(5)) * F(5, 6), F(5)) != p
          for p in range(80, 301, 5))
print(f"pitch round-trip x6/5 then x5/6 on-grid census: {bad}/45 values change")

table("10. Edit algebra + duration totals")
a = edit_duration(edit_pitch(LINES, F(6, 5)), F(3, 2))
b = edit_pitch(edit_duration(LINES, F(3, 2)), F(6, 5))
print(f"pitch/duration edits commute: {a == b}")
tot0 = sum(v[0] for _, v in LINES)
for factor in (F(3, 2), F(4, 3), F(5, 4), F(2, 3)):
    tot1 = sum(v[0] for _, v in edit_duration(LINES, factor))
    print(f"duration x{factor}: total {tot0} -> {tot1} ms "
          f"(exact target {float(tot0 * factor):.1f}, err {float(tot1 - tot0 * factor):+.1f})")

table("11. Decoder locality (pitch contour, 32 samples)")
base = decode_pitch_contour(LINES)
local = decode_pitch_contour(edit_pitch(LINES, F(3, 2), idx={3}))
glob = decode_pitch_contour(edit_pitch(LINES, F(3, 2)))
print(f"edit 1 phone: {sum(x != y for x, y in zip(base, local))}/32 samples change")
print(f"edit all phones: {sum(x != y for x, y in zip(base, glob))}/32 samples change")

table("12. Syntax validator census (single-field corruptions)")
caught = accepted = 0
for i, (p, v) in enumerate(LINES):
    for fi in range(5):
        for delta in (F(-1000), F(-1), F(1), F(1000)):
            nv = list(v)
            nv[fi] += delta
            text = render(LINES[:i] + ((p, tuple(nv)),) + LINES[i + 1:])
            try:
                parse(text)
                accepted += 1
            except ValueError:
                caught += 1
print(f"caught {caught}/{caught + accepted} single-field corruptions "
      "(range/syntax only; in-range wrong values pass by design)")
