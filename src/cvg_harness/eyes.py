"""eyes.py -- what the harness sees and what it can do without a model.

It holds no decision. Every choice (which pieces matter, whether the harness answers by itself) is made by the two
laws (laws.py); this file only measures and acts.

Seeing (any lvs store, any codebase):
  * the question's words, as lvs's own index sees words (codemap.words_of with lvs's STOP list);
  * the question's quoted text, if it has any (the longest "..." span);
  * candidates: the pieces holding the most question words, from lvs's word index (top 60);
  * per candidate, the 8-bit REL word:
        bits 0-1  QREL   0 the question quotes nothing; 1 it quotes, the piece holds no part of it;
                         2 the piece holds the quote's first 40 characters; 3 it holds the whole quote
                         (both compared with comment marks, docstring quotes and line breaks taken out)
        bits 2-4  SHARE  floor(7 * question words the piece holds / question words), 0..7
        bits 5-6  RANK   0 the piece alone holds the most question words; 1 tied for the most;
                         2 the next count down; 3 lower
        bit  7    DEF    the piece defines something (def, class, or an UPPER_NAME assignment)
Acting:
  * read(k): a piece's exact text (lvs store);
  * self_answer(k, question): the definition in piece k the question points at -- where the quote sits (a comment
    block belongs to the definition below it, a docstring to the one above), else the definition whose comments and
    docstring hold most question words -- written as 'NAME = expr -- file:line' or 'name -- file:line'.
"""
import re
from collections import Counter

from lvs import codemap as C
from lvs.skeleton import STOP

TOP = 60
QUOTE = re.compile(r'"([^"]+)"')
DEFLINE = re.compile(r'^\s*(?:async\s+def|def|class)\s+([A-Za-z_]\w*)')
ASSIGN = re.compile(r'^([A-Z][A-Z0-9_]{2,})\s*(?::[^=\n]+)?=(?!=)\s*(.*)$')
NUMERIC = re.compile(r'^[\s\d.eE+\-*/()_xXa-fA-F]+$')


def norm(text):
    t = re.sub(r'(?m)^[ \t]*(?:#+|//+|/\*+|\*+/|\*)[ \t]?', ' ', text)
    t = t.replace('"""', ' ').replace("'''", ' ')
    return re.sub(r'\s+', ' ', t).strip().lower()


class Store:
    """one lvs store, read once: map, word index, every piece's exact text"""

    def __init__(self, prefix):
        self.prefix = prefix
        self.meta = C.load_meta(prefix)
        self.index = C.load_index(prefix)
        self.texts = {k: v.decode('utf-8', 'replace') for k, v in C.read_pieces(C.store_paths(prefix)[1]).items()}
        self.root = C.display_root([f['path'] for f in self.meta['files']])
        self._norm = {}

    def n(self, k):
        if k not in self._norm:
            self._norm[k] = norm(self.texts[k])
        return self._norm[k]

    def where(self, k):
        fi, a, b = self.meta['spans'][k - 1]
        return self.meta['files'][fi]['path'], a, b

    def shown(self, k):
        path, a, b = self.where(k)
        return path[len(self.root):], a, b

    def holds(self, k, file, line):
        """piece k holds line `line` of a file whose path ends with `file`"""
        path, a, b = self.where(k)
        return (path == file or path.endswith('/' + file)) and a <= line <= b


def question_words(q):
    return sorted(C.words_of(q, STOP))


def quote_of(q):
    spans = QUOTE.findall(q)
    return max(spans, key=len).strip() if spans else ''


def is_def(text):
    return any(DEFLINE.match(ln) or ASSIGN.match(ln) for ln in text.splitlines())


def see(st, q):
    """the candidates for question q and their REL words: [(piece, word, held)], plus what the question is"""
    qw = question_words(q)
    quote = norm(quote_of(q))
    held = Counter()
    for w in qw:
        for k in st.index.get(w, ()):
            held[k] += 1
    ranked = sorted(held.items(), key=lambda kv: (-kv[1], kv[0]))[:TOP]
    levels = sorted({h for _, h in ranked}, reverse=True)
    top_n = sum(1 for _, h in ranked if levels and h == levels[0])
    out = []
    for k, h in ranked:
        if not quote:
            qrel = 0
        else:
            t = st.n(k)
            qrel = 3 if quote in t else 2 if quote[:40] in t else 1
        share = min(7, (7 * h) // max(1, len(qw)))
        pos = levels.index(h)
        rank = (0 if top_n == 1 else 1) if pos == 0 else 2 if pos == 1 else 3
        word = qrel | share << 2 | rank << 5 | int(is_def(st.texts[k])) << 7
        out.append((k, word, h))
    return out, dict(words=qw, quote=quote)


# ------------------------------------------------------------------ acting: the body's own answer ---
def definitions(text):
    """(line index, kind, name, expr) for every definition line in a piece"""
    out = []
    for i, ln in enumerate(text.splitlines()):
        m = DEFLINE.match(ln)
        if m:
            out.append((i, 'def', m.group(1), None))
            continue
        m = ASSIGN.match(ln)
        if m:
            expr = m.group(2).split('  #', 1)[0].split(' #', 1)[0].strip()
            out.append((i, 'assign', m.group(1), expr))
    return out


def quote_line(text, quote):
    """the line index where the (normalised) quote starts, or None"""
    if not quote:
        return None
    lines = text.splitlines()
    joined, starts = '', []
    for ln in lines:
        starts.append(len(joined))
        joined += norm(ln) + ' '
    at = joined.find(quote)
    if at < 0:
        at = joined.find(quote[:40])
    if at < 0:
        return None
    i = max(j for j, s in enumerate(starts) if s <= at)
    return i


def in_docstring(lines, i):
    """line i lies inside a triple-quoted string (counted from the piece's start)"""
    n = 0
    for ln in lines[:i]:
        n += ln.count('"""') + ln.count("'''")
    here = lines[i]
    return n % 2 == 1 or here.lstrip().startswith(('"""', "'''", 'r"""', "r'''"))


def self_answer(st, k, info):
    """the body's own answer from piece k: (answer text, kind) -- kind 0 nothing, 1 def/class,
    2 assignment of a numeric expression, 3 other assignment"""
    text = st.texts[k]
    lines = text.splitlines()
    defs = definitions(text)
    if not defs:
        return None, 0
    pick = None
    qi = quote_line(text, info['quote'])
    if qi is not None:
        if lines[qi].lstrip().startswith('#'):
            after = [d for d in defs if d[0] >= qi]
            pick = after[0] if after else None
        elif in_docstring(lines, qi):
            before = [d for d in defs if d[0] <= qi]
            pick = before[-1] if before else None
        else:
            same = [d for d in defs if d[0] == qi]
            before = [d for d in defs if d[0] <= qi]
            pick = same[0] if same else (before[-1] if before else None)
    if pick is None:
        qw = set(info['words'])
        best, best_s = None, -1
        for j, d in enumerate(defs):
            lo = defs[j - 1][0] + 1 if j else 0
            hi = defs[j + 1][0] if j + 1 < len(defs) else len(lines)
            s = len(qw & C.words_of('\n'.join(lines[lo:hi]), STOP))
            if s > best_s:
                best, best_s = d, s
        pick = best
    i, kind, name, expr = pick
    path, a, _ = st.shown(k)
    line = a + i
    if kind == 'def':
        return '%s — %s:%d' % (name, path, line), 1
    numeric = bool(expr) and bool(NUMERIC.match(expr)) and any(ch.isdigit() for ch in expr)
    return '%s = %s — %s:%d' % (name, expr, path, line), 2 if numeric else 3
