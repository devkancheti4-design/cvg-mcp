"""CVG (Core Vector Generaliser): two fixed laws answer questions about a codebase, or find the code that does.

For each question about a codebase (an lvs store), the laws find the code that answers it. When the code settles the
question word for word, they answer by themselves, with no model; otherwise they hand the model only the few pieces
that matter.

    from cvg_harness import Core
    core = Core('.lvs/code')
    print(core.render('Which function has this docstring: "..."?'))
"""

__version__ = "0.1.1"

from .core import Core, prepare, merge  # noqa: E402,F401
