"""cvg mcp -- one MCP server for an AI agent: lvs's own tools (map, files, find, get, build) plus `ask`, which returns
the laws' answer to a question about the codebase, or the few pieces of code they picked for the model to answer from.

    cvg mcp                            # the project in the current folder (store in .lvs/)
    cvg mcp --root ~/code/project      # another project folder
    cvg mcp --store /elsewhere/code    # a store kept somewhere else

Everything but `ask` is lvs's server, unchanged. `ask` only reads the store; the project's code is never run."""
import argparse
import os
import sys

from lvs import codemap
from lvs import mcp_server as M

from . import __version__
from .core import Core

INSTRUCTIONS = (
    "For any question about this codebase, call `ask` first, with the question in full words; put exact text from "
    "the code (a docstring, a comment, a message) in double quotes when you have it. If `ask` returns ANSWER, that "
    "is the answer. If it returns PIECES, answer from them when they hold the answer, and look up only what they do "
    "not settle. " + M.INSTRUCTIONS
)

ASK = {"name": "ask", "title": "Ask the laws",
       "description": "A question about this codebase, in words. Returns ANSWER when the laws settle it from the "
                      "code by themselves (a name or a value, with file and line); otherwise PIECES: the few exact "
                      "pieces of code most likely to hold the answer, with files and lines. Call this before "
                      "find and get.",
       "inputSchema": {"type": "object", "properties": {
           "question": {"type": "string", "description": "the question; quote the code's own words in double "
                                                         "quotes when you have them"}},
           "required": ["question"]},
       "annotations": M.READ_ONLY}


class Server(M.Server):
    """lvs's MCP server with the `ask` tool added"""

    def __init__(self, root, store):
        super().__init__(root, store)
        self._core, self._key = None, None

    def core(self):
        """the harness over the store, loaded again whenever `build` (or anything else) changed the store"""
        key = tuple((os.path.getmtime(p), os.path.getsize(p)) for p in codemap.store_paths(self.store))
        if key != self._key:
            self._core, self._key = Core(self.store), key
        return self._core

    def call(self, params):
        if params.get("name") != "ask":
            return super().call(params)
        args = params.get("arguments") or {}
        q = args.get("question") if isinstance(args, dict) else None
        if not isinstance(q, str) or not q.strip():
            ok, text = False, "ask needs a question (a string)"
        elif not os.path.exists(codemap.store_paths(self.store)[0]):
            ok, text = False, f"No map yet for {self.root}: call `build` first."
        else:
            try:
                ok, text = True, self.core().render(q.strip()).rstrip("\n")
            except Exception as e:              # report it to the agent; the server keeps running
                ok, text = False, f"{type(e).__name__}: {e}"
        return {"content": [{"type": "text", "text": text}], "isError": not ok}

    def handle(self, msg):
        reply = M.Server.handle(self, msg)
        if isinstance(reply, dict) and isinstance(msg, dict) and isinstance(reply.get("result"), dict):
            if msg.get("method") == "tools/list":
                reply["result"] = {"tools": [ASK] + M.TOOLS}
            elif msg.get("method") == "initialize":
                reply["result"]["serverInfo"] = {"name": "cvg", "title": "CVG: the laws' answers and lvs lookups",
                                                 "version": __version__}
                reply["result"]["instructions"] = INSTRUCTIONS
        return reply


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cvg mcp", description="Serve the laws' `ask` and lvs's map and exact lookups "
                                 "of a codebase to an AI agent over MCP (stdio).")
    ap.add_argument("--root", default=".", help="the project folder (default: the current folder)")
    ap.add_argument("--store", help="map/store prefix, relative to the project (default: .lvs/code)")
    args = ap.parse_args(argv)
    root = os.path.abspath(os.path.expanduser(args.root))
    store = os.path.join(root, os.path.expanduser(args.store or codemap.DEFAULT_STORE))
    real_out = sys.stdout.buffer
    sys.stdout = sys.stderr             # only protocol messages may reach the real stdout
    server = Server(root, store)
    print(f"cvg mcp {__version__}: project {root}, store {store}"
          + ("" if server.can_build else " (outside the project, so the build tool is off)"), file=sys.stderr, flush=True)
    M.serve(server, sys.stdin.buffer, real_out)
