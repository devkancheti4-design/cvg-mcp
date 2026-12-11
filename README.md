# CVG

An MCP server that lets an AI agent ask questions about a Python codebase.

CVG (Core Vector Generaliser) adds one tool, `ask`. Two fixed laws read each question and decide what comes back,
without calling a model:

| Reply | What the agent gets | When |
|---|---|---|
| **ANSWER** | a name or a value, with file and line | the code settles the question word for word |
| **PIECES** | the code most likely to hold the answer: at most 3 pieces, 16 lines each | the question needs judgment |
| **NO PIECE** | nothing, so it looks the answer up | the laws found no match |

The server also has the tools of [lvs](https://github.com/devkancheti4-design/live-vector-space), which CVG is built
on: `map`, `files`, `find`, `get` and `build`.

## Add it to Claude Code

```bash
pip install git+https://github.com/devkancheti4-design/cvg-mcp
```

Then, in your project:

```bash
lvs build
claude mcp add cvg -- cvg mcp --root "$PWD"
```

`lvs build` makes the map that CVG reads, in `.lvs/`. Run it again when the code changes, or let the agent do it with
the `build` tool.

For any other MCP client:

```json
{
  "mcpServers": {
    "cvg": { "command": "cvg", "args": ["mcp", "--root", "/path/to/your-project"] }
  }
}
```

## Measured

In a test whose rules were fixed before it ran, Claude Code with Sonnet 5.5 answered 480 questions about two Python
codebases (14.5 MB and 11.9 MB). The laws had been set on eight other codebases.

| | lvs alone | lvs with CVG |
|---|---|---|
| Right answers | 472 of 480 | 478 of 480 |
| Answered by the laws, with no model | none | 276, all right |
| Context at the end of a session, on average | 120,183 tokens | 53,674 tokens |
| Cost of all 10 sessions | $15.50 | $3.42 |

**This is not a comparison with plain grep, which is probably cheaper.** In
[lvs's benchmark](https://github.com/devkancheti4-design/live-vector-space/blob/main/MILESTONE.md), on the same two
codebases, the same model with plain grep got 477 of 480 similar questions right and used fewer tokens than lvs alone.
CVG has not been tested against grep.

## Limits

- **The laws answer by themselves only when a question quotes the code's own words**, such as a docstring or a comment.
  In the test, all 190 hand-written questions went to the model.
- **Python only.**
- **The test gave 48 questions at a time** (`cvg prepare`, below). The `ask` tool makes the same decisions, but its
  token use has not been measured.
- **The laws are fixed.** They don't learn from your code. CVG runs on your machine and makes no network calls.

## Without MCP

```bash
cvg ask 'Which function has this docstring: "Round a money amount to whole cents, halves going up."?'
cvg prepare questions.txt --out run/      # a numbered list, one question per line: "1. ...", "2. ..."
cvg merge run/laws_answers.txt model_answers.txt --out answers.txt
cvg check                                 # confirms the laws are unchanged
```

`prepare` writes the laws' own answers to `run/laws_answers.txt`. The questions left for your model go to
`run/questions.txt`, each with its pieces. Save your model's numbered answers as `model_answers.txt`, and `merge` puts
the two together.

From Python:

```python
from cvg_harness import Core

core = Core(".lvs/code")
print(core.render("Which function chooses the carrier for a parcel?"))
```

## Price

Free for personal use, study, non-commercial research and open-source work, and for a 30-day commercial trial. After
that, $9 a month per developer. See [PRICING.md](PRICING.md) and [LICENSE](LICENSE).
