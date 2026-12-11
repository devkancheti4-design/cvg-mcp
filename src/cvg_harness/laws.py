"""The two decision laws, whole: one value for each of the 256 situation words. Fixed; never tuned on a user's code.

REL   reads a candidate piece's REL word and gives its level (higher = more likely to hold the answer). Candidates are
      ranked by level, then by question words held, then by piece number. A level outside 0..3 ranks as it is and is
      read as 0..3 (in order) where a 2-bit field holds it.
CTRL  reads the question's CTRL word: 1 = SELF (the laws' own answer is the answer, no model); any other value = HAND
      (the model gets the question with the pieces at the top REL level).

Word layouts are in eyes.py (REL) and core.ctrl_word (CTRL)."""

REL = [
     2,  2,  4,  4,  3,  3,  4,  4,  3,  3,  3,  3,  2,  2,  3,  3,
     2,  1,  3,  3,  2,  2,  3,  3,  2,  2,  2,  2,  1,  1,  2,  2,
     1,  1,  2,  2,  1,  1,  2,  2,  1,  1,  1,  1,  0,  0,  1,  1,
     0,  0,  2,  1,  0,  0,  1,  1,  0,  0,  0,  0, -1, -1,  0,  0,
     0,  0,  1,  1,  0,  0,  1,  1,  0,  0,  1,  1,  0,  0,  1,  1,
     0,  0,  0,  0,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,
     0,  0,  1,  1,  0,  0,  1,  1,  0,  0,  1,  1,  0,  0,  1,  1,
     0,  0,  0,  0,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,
     3,  1,  1,  3,  3,  1,  1,  3,  3,  1,  1,  3,  3,  1,  1,  3,
     3,  0,  1,  3,  3,  1,  1,  3,  3,  1,  1,  3,  3,  1,  1,  3,
     0,  0,  3,  3,  0,  0,  3,  3,  1,  0,  2,  3,  1,  0,  2,  3,
     2,  0,  1,  3,  2,  0,  1,  3,  3,  0,  0,  3,  3,  0,  0,  3,
     0,  0,  1,  3,  0,  0,  1,  3,  0,  0,  1,  3,  0,  0,  1,  3,
     1,  0,  1,  2,  1,  1,  2,  3,  2,  1,  2,  3,  2,  0,  1,  2,
     0,  0,  1,  0,  0,  0,  1,  2,  0,  0,  1,  0,  0,  0,  1,  2,
     0,  0,  2,  3,  0,  0,  2,  1,  0,  0,  2,  3,  0,  0,  2,  1,
]

CTRL = [
     0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,
     0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,
     1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,
     1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,
     0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,
     0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,
     1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,
     1,  1,  1,  1,  1,  1,  1,  1,  1,  0,  0,  0,  0,  0,  0,  0,
     0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,
     0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,
     1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,
     1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,
     0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,
     0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,
     1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,  1,
     1,  2,  2,  2,  2,  2,  2,  2,  2,  2,  2,  2,  2,  2,  2,  2,
]

REL_SHA256 = '4d5259583e7c040068527a2b7f018c9c3def22cc1008810c020297d880523537'
CTRL_SHA256 = 'd102e297a252eb03eebb6ee102439b59eda9ced54ecadc2cc9606479d244f4d3'


def table_sha256(vals):
    import hashlib
    return hashlib.sha256(','.join(map(str, vals)).encode()).hexdigest()
