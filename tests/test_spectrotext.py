import unittest
from fractions import Fraction as F

from spectrotext_lab import (
    GRID, PHONES, decode_pitch_contour, edit_drift, edit_duration,
    edit_loudness, edit_pitch, edit_replace, edit_replace_symbol_only,
    encode, make_utterance, parse, quantisation_census, quantise,
    recover_phone, recovery_census, render, text_cost,
)

LINES = encode(make_utterance(list("maieousa")))


class TestQuantise(unittest.TestCase):
    def test_round_half_up(self):
        self.assertEqual(quantise(F(142), F(5)), F(140))
        self.assertEqual(quantise(F(285, 2), F(5)), F(145))  # 142.5 -> 145
        self.assertEqual(quantise(F(-25, 2), F(1)), F(-12))  # -12.5 -> -12

    def test_census_pitch(self):
        c = quantisation_census(F(5), 80, 300)
        self.assertEqual(c["n"], 881)
        self.assertEqual(c["max_err"], F(5, 2))
        self.assertEqual(c["mean_err"], F(1100, 881))
        self.assertEqual(c["n_images"], 45)

    def test_finer_grid_smaller_error(self):
        errs = [quantisation_census(s, 80, 300)["mean_err"]
                for s in (F(20), F(10), F(5), F(1))]
        self.assertEqual(errs, sorted(errs, reverse=True))


class TestEncodeParse(unittest.TestCase):
    def test_round_trip(self):
        self.assertEqual(parse(render(LINES)), LINES)

    def test_canonical_a_line(self):
        self.assertIn("a 120 140 -12 750 1100", render(LINES))

    def test_validator_rejects(self):
        good = render(LINES)
        for bad in (good.replace("140", "", 1),
                    good.replace("90", "-90", 1),
                    good.replace("m ", "x ", 1),
                    good.replace("120", "0", 1),
                    good.replace("-18", "18", 1),
                    good.replace("\n", " 99\n", 1)):
            with self.assertRaises(ValueError):
                parse(bad)

    def test_validator_accepts_float_pitch(self):
        # Syntax-valid but off-grid: a validator cannot catch this.
        lines = parse(render(LINES).replace("120", "120.5", 1))
        self.assertEqual(lines[0][1][1], F(241, 2))


class TestRecovery(unittest.TestCase):
    def test_formants_beat_all_fields(self):
        all_f = recovery_census((0, 1, 2, 3, 4))
        form = recovery_census((3, 4))
        self.assertEqual((all_f[0], all_f[1]), (34, 40))
        self.assertEqual((form[0], form[1]), (37, 40))

    def test_prosody_only_weak(self):
        self.assertEqual(recovery_census((0, 1, 2))[0], 27)
        self.assertEqual(recovery_census((0,))[0], 11)

    def test_coarser_grid_can_help(self):
        coarse = recovery_census((0, 1, 2, 3, 4),
                                  grid=(F(20), F(10), F(2), F(100), F(100)))
        self.assertEqual(coarse[0], 36)  # > 34 at default grid

    def test_speaker_pitch_scale_breaks_raw(self):
        for scale, want in ((F(1), 8), (F(5, 4), 8), (F(3, 2), 7), (F(2), 6)):
            got = sum(
                recover_phone(encode(make_utterance([p], pitch_scale=scale))[0][1])[0] == p
                for p in PHONES)
            self.assertEqual(got, want)


class TestEdits(unittest.TestCase):
    def test_symbol_only_replace_never_changes_identity(self):
        for i, (p, _) in enumerate(LINES):
            for target in "aeiou":
                if target == p:
                    continue
                line = edit_replace_symbol_only(LINES, i, target)[i]
                self.assertEqual(recover_phone(line[1])[0],
                                 recover_phone(LINES[i][1])[0])

    def test_full_replace_mostly_works(self):
        ok = tot = 0
        for i, (p, _) in enumerate(LINES):
            for target in "aeiou":
                if target == p:
                    continue
                tot += 1
                line = edit_replace(LINES, i, target)[i]
                ok += recover_phone(line[1])[0] == target
        self.assertGreaterEqual(ok, tot - 3)

    def test_pitch_duration_commute(self):
        a = edit_duration(edit_pitch(LINES, F(6, 5)), F(3, 2))
        b = edit_pitch(edit_duration(LINES, F(3, 2)), F(6, 5))
        self.assertEqual(a, b)

    def test_loudness_no_drift(self):
        cur = LINES
        for _ in range(10):
            cur = edit_loudness(cur, F(1))
        self.assertEqual(cur, edit_loudness(LINES, F(10)))

    def test_repeated_pitch_edit_drifts(self):
        cur, once = edit_drift(LINES, F(21, 20), 20)
        diffs = [abs(a[1][1] - b[1][1]) for a, b in zip(cur, once) if a != b]
        self.assertEqual(len(diffs), 7)
        self.assertEqual(max(diffs), F(15))

    def test_round_trip_exact_on_grid(self):
        for p in range(80, 301, 5):
            back = quantise(quantise(F(p) * F(6, 5), F(5)) * F(5, 6), F(5))
            self.assertEqual(back, F(p))

    def test_unvoiced_pitch_untouched(self):
        edited = edit_pitch(LINES, F(2))
        self.assertEqual([v[1] for p, v in edited if p == "s"], [F(0)])

    def test_duration_total_quantisation_error(self):
        tot0 = sum(v[0] for _, v in LINES)
        tot1 = sum(v[0] for _, v in edit_duration(LINES, F(3, 2)))
        self.assertEqual((tot0, tot1), (F(910), F(1380)))  # exact: 1365


class TestDecoderAndCost(unittest.TestCase):
    def test_edit_locality(self):
        base = decode_pitch_contour(LINES)
        edited = decode_pitch_contour(edit_pitch(LINES, F(3, 2), idx={3}))
        changed = [i for i, (a, b) in enumerate(zip(base, edited)) if a != b]
        self.assertEqual(len(base), 32)
        self.assertEqual(len(changed), 7)

    def test_text_cost(self):
        chars, secs = text_cost(LINES)
        self.assertEqual(chars, 176)
        self.assertEqual(secs, F(91, 100))
        self.assertGreater(chars / secs, 190)  # chars per second of speech


if __name__ == "__main__":
    unittest.main()
