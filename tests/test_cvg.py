"""Tests for cvg-harness: the laws are intact, the harness answers and hands pieces on a small real store, the CLI and the
MCP server work. Standard library only:  python -m unittest discover -s tests"""
import contextlib
import io
import json
import os
import tempfile
import textwrap
import unittest

from lvs import codemap

from cvg_harness import Core, cli, laws
from cvg_harness.core import ctrl_word
from cvg_harness.mcp import Server

FILES = {
    'shop/cart.py': '''
        """Shopping cart: holds items and works out totals."""

        # Largest number of distinct items one cart may hold before checkout refuses it.
        MAX_CART_ITEMS = 250

        # Seconds an idle cart is kept before it is emptied.
        CART_IDLE_SECONDS = 60 * 30


        class Cart:
            """A customer's cart of items."""

            def __init__(self):
                self.items = {}

            def add(self, sku, qty=1):
                """Put qty units of an item in the cart, refusing once the cart is full."""
                if sku not in self.items and len(self.items) >= MAX_CART_ITEMS:
                    raise ValueError("cart is full")
                self.items[sku] = self.items.get(sku, 0) + qty

            def total(self, prices):
                """Work out what the whole cart costs from a price list keyed by item."""
                return sum(prices[sku] * qty for sku, qty in self.items.items())
        ''',
    'shop/tax.py': '''
        """Sales tax rules."""

        # Share of the price added as tax when no regional rule applies.
        DEFAULT_TAX_RATE = 0.08


        def tax_for(amount, region=None):
            """Return the tax owed on an amount, using the region's rate when one is known."""
            rates = {"north": 0.05, "south": 0.07}
            return amount * rates.get(region, DEFAULT_TAX_RATE)


        def round_cents(value):
            """Round a money amount to whole cents, halves going up."""
            return int(value * 100 + 0.5) / 100
        ''',
    'shop/ship.py': '''
        """Shipping: which carrier and what it costs."""


        def pick_carrier(weight_kg, express=False):
            """Choose the cheapest carrier that can take a parcel of this weight, or the fastest one for express."""
            if express:
                return "air"
            return "post" if weight_kg < 2 else "road"


        def ship_cost(weight_kg, express=False):
            """What sending a parcel costs, by carrier and weight."""
            base = {"air": 20.0, "post": 4.0, "road": 9.0}[pick_carrier(weight_kg, express)]
            return base + 1.5 * weight_kg
        ''',
}


def read(path):
    with open(path) as fh:
        return fh.read()


def build_store(root):
    for rel, text in FILES.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as fh:
            fh.write(textwrap.dedent(text).lstrip('\n'))
    prefix = os.path.join(root, '.lvs', 'code')
    with contextlib.redirect_stdout(io.StringIO()):
        codemap.main(['build', os.path.join(root, 'shop'), '--store', prefix])
    return prefix


class LawsTest(unittest.TestCase):
    def test_tables_whole_and_intact(self):
        self.assertEqual(len(laws.REL), 256)
        self.assertEqual(len(laws.CTRL), 256)
        self.assertEqual(laws.table_sha256(laws.REL), laws.REL_SHA256)
        self.assertEqual(laws.table_sha256(laws.CTRL), laws.CTRL_SHA256)

    def test_never_answers_without_the_whole_quote(self):
        # on every word ctrl_word can make (QIN, bit 5, is set only with QUOTE, bit 4), SELF needs QUOTE and QIN: the
        # laws answer by themselves only when the question quotes the code and the top piece holds the whole quote
        for w in range(256):
            if w >> 5 & 1 and not w >> 4 & 1:
                continue                                                    # QIN without QUOTE never occurs
            if laws.CTRL[w] == 1:
                self.assertTrue(w >> 4 & 1 and w >> 5 & 1, w)

    def test_qin_needs_a_quote(self):
        class St:
            def n(self, k):
                return 'anything at all'
        for kind in range(4):
            self.assertFalse(ctrl_word([3], [], 1, St(), {'quote': ''}, kind) >> 5 & 1)


class HarnessTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.prefix = build_store(cls.tmp.name)
        cls.core = Core(cls.prefix)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_answers_a_quoted_docstring_itself(self):
        q = ('Which function has this docstring: "Round a money amount to whole cents, halves going up."? '
             'Give its name and file.')
        d = self.core.decide(q)
        self.assertEqual(d['act'], 1, d)
        self.assertTrue(d['answer'].startswith('round_cents — '), d['answer'])
        self.assertIn('tax.py:', d['answer'])

    def test_answers_a_quoted_constant_itself(self):
        q = ('A constant is documented in the code as: "Largest number of distinct items one cart may hold before '
             'checkout refuses it." What is its value?')
        d = self.core.decide(q)
        self.assertEqual(d['act'], 1, d)
        self.assertTrue(d['answer'].startswith('MAX_CART_ITEMS = 250 — '), d['answer'])

    def test_hands_a_plain_question_to_the_model(self):
        q = 'Which function chooses the carrier for a parcel?'
        d = self.core.decide(q)
        self.assertEqual(d['act'], 0)
        self.assertIsNone(d['answer'])
        self.assertTrue(d['hand'])
        text = self.core.render(q, d)
        self.assertTrue(text.startswith('PIECES '))
        self.assertIn('def pick_carrier', text)

    def test_no_piece(self):
        d = self.core.decide('What does the zebra quartz flamingo do?')
        self.assertEqual((d['act'], d['hand']), (0, []))
        self.assertTrue(self.core.render('What does the zebra quartz flamingo do?', d).startswith('NO PIECE'))

    def test_ctrl_word_layout(self):
        class St:
            def n(self, k):
                return 'the whole quote here'
        w = ctrl_word([3, 3, 1], [], 7, St(), {'quote': 'whole quote'}, 2)
        self.assertEqual(w, 3 | 2 << 2 | 1 << 4 | 1 << 5 | 2 << 6)
        self.assertEqual(ctrl_word([4], [], 7, St(), {'quote': ''}, 0), 3 | 1 << 2)      # TOP read 0..3

    def test_prepare_and_merge(self):
        qfile = os.path.join(self.tmp.name, 'q.txt')
        with open(qfile, 'w') as fh:
            fh.write('1. Which function has this docstring: "Round a money amount to whole cents, halves going up."? '
                     'Give its name and file.\n2. Which function chooses the carrier for a parcel?\n')
        out = os.path.join(self.tmp.name, 'run')
        with contextlib.redirect_stdout(io.StringIO()):
            cli.main(['prepare', qfile, '--out', out, '--store', self.prefix])
        laws_answers = read(os.path.join(out, 'laws_answers.txt'))
        model_q = read(os.path.join(out, 'questions.txt'))
        self.assertTrue(laws_answers.startswith('1. round_cents — '))
        self.assertTrue(model_q.startswith('1 questions about one codebase.'))
        self.assertIn('2. Which function chooses the carrier', model_q)
        model = os.path.join(self.tmp.name, 'model.txt')
        with open(model, 'w') as fh:
            fh.write('1. something else — x.py:1\n2. pick_carrier — shop/ship.py:4\n')
        final = os.path.join(self.tmp.name, 'final.txt')
        with contextlib.redirect_stdout(io.StringIO()):
            cli.main(['merge', os.path.join(out, 'laws_answers.txt'), model, '--out', final])
        lines = read(final).splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].startswith('1. round_cents'))            # the laws' line wins its number
        self.assertTrue(lines[1].startswith('2. pick_carrier'))

    def test_cli_ask(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.main(['ask', 'Which function has this docstring: "What sending a parcel costs, by carrier and '
                             'weight."?', '--store', self.prefix, '--json'])
        d = json.loads(buf.getvalue())
        self.assertEqual(d['act'], 'SELF')
        self.assertTrue(d['answer'].startswith('ship_cost — '))

    def test_mcp(self):
        server = Server(self.tmp.name, self.prefix)
        init = server.handle({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                              'params': {'protocolVersion': '2025-06-18'}})
        self.assertEqual(init['result']['serverInfo']['name'], 'cvg')
        self.assertIn('call `ask` first', init['result']['instructions'])
        tools = server.handle({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'})['result']['tools']
        self.assertEqual([t['name'] for t in tools], ['ask', 'map', 'files', 'find', 'get', 'build'])
        r = server.handle({'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call', 'params': {'name': 'ask', 'arguments': {
            'question': 'A constant is documented in the code as: "Share of the price added as tax when no regional '
                        'rule applies." What is its value?'}}})['result']
        self.assertFalse(r['isError'])
        self.assertIn('DEFAULT_TAX_RATE = 0.08', r['content'][0]['text'])
        r = server.handle({'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call',
                           'params': {'name': 'ask', 'arguments': {}}})['result']
        self.assertTrue(r['isError'])
        r = server.handle({'jsonrpc': '2.0', 'id': 5, 'method': 'tools/call',
                           'params': {'name': 'find', 'arguments': {'words': ['carrier']}}})['result']
        self.assertFalse(r['isError'])
        self.assertIn('pick_carrier', r['content'][0]['text'])


class CheckTest(unittest.TestCase):
    def test_check(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.main(['check'])
        self.assertIn('both laws intact', buf.getvalue())


if __name__ == '__main__':
    unittest.main()
