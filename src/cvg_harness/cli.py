"""cvg -- the laws do the code understanding; your model answers only what they hand it.

    cvg ask "QUESTION" [--store PREFIX] [--json]        one question: the laws' answer, or the pieces they picked
    cvg prepare QUESTIONS.txt --out DIR [--store PREFIX] a numbered question list (the measured setting): the laws'
                                                         own answers, and a questions file for your model
    cvg merge DIR/laws_answers.txt MODEL_ANSWERS.txt --out FINAL.txt
                                                         the laws' answers first, then the model's for the rest
    cvg mcp [--root DIR] [--store PREFIX]               MCP server: `ask` plus lvs's map, files, find, get, build
    cvg check                                           the laws are intact and lvs is recent enough

The store is lvs's (`lvs build` in your project makes .lvs/code); without --store, cvg finds .lvs/code in this
folder or a parent, as lvs does."""
import argparse
import json
import os
import re
import sys

from . import __version__

LVS_MIN = (0, 2, 1)


def _store(arg):
    from lvs import codemap
    return codemap.resolve_store(arg)


def _version_tuple(v):
    return tuple(int(x) for x in re.findall(r'\d+', v)[:3])


def cmd_check(_):
    import lvs
    from . import laws
    problems = []
    for name, vals, want in (('REL', laws.REL, laws.REL_SHA256), ('CTRL', laws.CTRL, laws.CTRL_SHA256)):
        if len(vals) != 256 or laws.table_sha256(vals) != want:
            problems.append('the %s law has been changed (its table no longer matches its checksum)' % name)
    if _version_tuple(lvs.__version__) < LVS_MIN:
        problems.append('lvs %s is too old: cvg needs live-vector-space %s or later' % (lvs.__version__,
                                                                                    '.'.join(map(str, LVS_MIN))))
    if problems:
        raise SystemExit('cvg check: ' + '; '.join(problems))
    print('cvg %s: both laws intact (256 words each), lvs %s' % (__version__, lvs.__version__))


def cmd_ask(a):
    from .core import Core
    core = Core(_store(a.store))
    d = core.decide(a.question)
    if a.json:
        print(json.dumps(dict(question=a.question, act='SELF' if d['act'] == 1 else 'HAND', answer=d['answer'],
                              pieces=d['hand'], text=core.render(a.question, d)), ensure_ascii=False, indent=1))
    else:
        sys.stdout.write(core.render(a.question, d))


def cmd_prepare(a):
    from .core import Core, prepare
    core = Core(_store(a.store))
    selfs, text, dec = prepare(core, a.questions)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, 'questions.txt'), 'w') as fh:
        fh.write(text)
    with open(os.path.join(a.out, 'laws_answers.txt'), 'w') as fh:
        fh.write(''.join(selfs[n] + '\n' for n in sorted(selfs)))
    with open(os.path.join(a.out, 'decisions.json'), 'w') as fh:
        json.dump({str(k): v for k, v in dec.items()}, fh, indent=1)
    print('%d questions: the laws answered %d themselves (%s), %d go to your model (%s, %d bytes)'
          % (len(dec), len(selfs), os.path.join(a.out, 'laws_answers.txt'), len(dec) - len(selfs),
             os.path.join(a.out, 'questions.txt'), len(text.encode())))


def cmd_merge(a):
    from .core import merge
    selfs = {}
    with open(a.laws_answers, encoding='utf-8') as fh:
        for line in fh:
            m = re.match(r'^(\d+)\.\s', line)
            if m:
                selfs[int(m.group(1))] = line.rstrip('\n')
    merge(selfs, a.model_answers, a.out)
    print('wrote %s: %d answers from the laws, the rest from %s' % (a.out, len(selfs), a.model_answers))


def main(argv=None):
    ap = argparse.ArgumentParser(prog='cvg', description=__doc__.split('\n\n')[0].strip(),
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--version', action='version', version='cvg %s' % __version__)
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('ask', help="one question: the laws' answer, or the pieces they picked")
    s.add_argument('question')
    s.add_argument('--store', help='lvs map/store prefix (default: .lvs/code here or in a parent)')
    s.add_argument('--json', action='store_true', help='print the decision as JSON')
    s = sub.add_parser('prepare', help="a numbered question list: the laws' answers and your model's questions file")
    s.add_argument('questions', help='a text file, one question per line as "N. question"')
    s.add_argument('--out', required=True, help='folder for questions.txt, laws_answers.txt, decisions.json')
    s.add_argument('--store', help='lvs map/store prefix (default: .lvs/code here or in a parent)')
    s = sub.add_parser('merge', help="the laws' answers first, then your model's for the other numbers")
    s.add_argument('laws_answers')
    s.add_argument('model_answers')
    s.add_argument('--out', required=True)
    sub.add_parser('mcp', help='MCP server (stdio): ask, plus lvs map, files, find, get, build', add_help=False)
    sub.add_parser('check', help='the laws are intact and lvs is recent enough')
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ['mcp']:
        from .mcp import main as mcp_main
        return mcp_main(argv[1:])
    a = ap.parse_args(argv)
    {'ask': cmd_ask, 'prepare': cmd_prepare, 'merge': cmd_merge, 'check': cmd_check}[a.cmd](a)
