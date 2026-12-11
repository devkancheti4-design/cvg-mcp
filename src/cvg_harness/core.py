"""core.py -- the harness: the laws do the code understanding, the body carries out their acts, and the model gets only
what the laws hand it.

Per question (no model):
  1. the eyes (eyes.see) list the candidate pieces and their 8-bit REL words;
  2. the REL law gives each a level; candidates are ranked by level, then question words held, then piece number;
  3. the body reads the top piece and writes its own answer (eyes.self_answer);
  4. the CTRL law reads the 8-bit CTRL word (ctrl_word) and acts:
       1  SELF  the body's answer is the answer (no model);
       0  HAND  the question goes to the model with the pieces at the top REL level (at most 3; none if that level
                is 0), under the question."""
import os
import re

from . import eyes as E
from .laws import CTRL, REL

HAND_MAX = 3
WINDOW = (5, 10)                     # lines shown before and after a handed piece's best line (16 in all)


def ctrl_word(levels, cands, top_k, st, info, kind):
    """the CTRL word (8 bits, bit 0 first):
      bits 0-1  TOP    the REL level of the top candidate, read 0..3 in order (below 0 as 0, above 3 as 3)
      bits 2-3  NTOP   how many candidates share that level: 0 none, 1, 2, 3 = three or more
      bit  4    QUOTE  the question quotes something
      bit  5    QIN    the top candidate holds the whole quote
      bits 6-7  KIND   the body's own answer: 0 none, 1 a def/class name, 2 a numeric assignment, 3 another assignment"""
    top = max(0, min(3, levels[0])) if levels else 0
    ntop = min(3, sum(1 for v in levels if v == levels[0])) if levels else 0
    quote = int(bool(info['quote']))
    qin = int(bool(info['quote']) and top_k is not None and info['quote'] in st.n(top_k))
    return top | ntop << 2 | quote << 4 | qin << 5 | kind << 6


def ranked(cands, REL):
    return sorted(cands, key=lambda c: (-REL[c[1]], -c[2], c[0]))


class Core:
    """the harness over one lvs store (the prefix lvs uses, e.g. .lvs/code)"""

    def __init__(self, store_prefix, rel=None, ctrl=None):
        self.st = E.Store(store_prefix)
        self.REL = REL if rel is None else rel
        self.CTRL = CTRL if ctrl is None else ctrl

    def decide(self, q):
        cands, info = E.see(self.st, q)
        r = ranked(cands, self.REL)
        levels = [self.REL[c[1]] for c in r]
        top_k = r[0][0] if r else None
        ans, kind = E.self_answer(self.st, top_k, info) if r else (None, 0)
        w = ctrl_word(levels, cands, top_k, self.st, info, kind)
        # the CTRL law's acts are 1 (SELF) and 0 (HAND); any other value is not SELF: the model gets the question
        act = 1 if (self.CTRL[w] == 1 and ans) else 0                      # no answer of its own: the model gets it
        hand = [c[0] for c, v in zip(r, levels) if v == levels[0]][:HAND_MAX] if r and levels[0] >= 1 else []
        return dict(act=act, answer=ans if act == 1 else None, hand=hand, ctrl_word=w, ctrl_law=self.CTRL[w],
                    top=top_k, top_levels=levels[:5], info_quote=bool(info['quote']), words=info['words'])

    def piece_text(self, k, words, quote):
        """a handed piece, exact: the WINDOW lines around the quote (or the line holding the most question words),
        the whole piece when it is no longer than that; a cut piece says how to print all of it"""
        st = self.st
        path, a, b = st.shown(k)
        text = st.texts[k]
        lines = text.splitlines(True)
        head = '--- piece %d (%s lines %d-%d) ---\n' % (k, path, a, b)
        if len(lines) <= WINDOW[0] + WINDOW[1] + 1:
            return head + text + ('' if text.endswith('\n') else '\n')
        i = E.quote_line(text, quote)
        if i is None:
            qw = set(words)
            i = max(range(len(lines)), key=lambda j: (len(qw & E.C.words_of(lines[j], E.STOP)), -j))
        lo = max(0, i - WINDOW[0])
        hi = min(len(lines), lo + WINDOW[0] + WINDOW[1] + 1)
        lo = max(0, hi - (WINDOW[0] + WINDOW[1] + 1))
        return (head + ''.join(lines[lo:hi]) + ('' if lines[hi - 1].endswith('\n') else '\n')
                + '(lines %d-%d of piece %d shown; `get %d` prints all of it)\n' % (a + lo, a + hi - 1, k, k))

    def render(self, q, d=None):
        """one question, as `cvg ask` prints it and the MCP `ask` tool returns it"""
        d = d or self.decide(q)
        if d['act'] == 1:
            return 'ANSWER (the laws answered this themselves, no model needed): %s\n' % d['answer']
        if not d['hand']:
            return ('NO PIECE: the laws found no piece for this question. Look it up with lvs '
                    '(map, files, find, get).\n')
        quote = E.norm(E.quote_of(q))
        return ('PIECES the laws found most likely to hold the answer (exact code, with files and lines). Answer from '
                'them when they hold the answer, and look up only what they do not settle.\n'
                + ''.join(self.piece_text(k, d['words'], quote) for k in d['hand']))


def prepare(core, questions_path):
    """the laws' decisions for one question set: (SELF answers {n: line}, the model's questions file text, decisions)"""
    qs = []
    with open(questions_path) as fh:
        for line in fh:
            m = re.match(r'^(\d+)\.\s(.*)$', line.rstrip('\n'))
            if m:
                qs.append((int(m.group(1)), m.group(2)))
    selfs, blocks, dec = {}, [], {}
    for n, q in qs:
        d = core.decide(q)
        dec[n] = d
        if d['act'] == 1:
            selfs[n] = '%d. %s' % (n, d['answer'])
            continue
        quote = E.norm(E.quote_of(q))
        block = '%d. %s\n' % (n, q)
        if d['hand']:
            block += ''.join(core.piece_text(k, d['words'], quote) for k in d['hand'])
        else:
            block += '(the laws found no piece for this question)\n'
        blocks.append(block)
    head = ('%d questions about one codebase. Answer every one, numbered as below. Under each question are the code '
            'pieces the harness\'s laws found most likely to hold its answer, exact, with their files and lines.\n\n'
            % len(blocks))
    return selfs, head + '\n'.join(blocks), dec


def merge(selfs, model_answers, out):
    """the laws' own answers first, then the model's lines for the other numbers"""
    lines = [selfs[n] for n in sorted(selfs)]
    if os.path.exists(model_answers):
        with open(model_answers, encoding='utf-8', errors='replace') as fh:
            for line in fh:
                m = re.match(r'^\s*(\d+)\s*[.)]', line)
                if m and int(m.group(1)) not in selfs:
                    lines.append(line.rstrip('\n'))
    with open(out, 'w') as fh:
        fh.write('\n'.join(lines) + '\n')
