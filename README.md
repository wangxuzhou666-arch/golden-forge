# golden-forge

Most LLM eval frameworks start by asking for a golden set. Almost none of them help you build one.

That gap is where eval projects actually die. Building a golden set means a human has to sit down and make hundreds of judgment calls, and the friction of making one call decides whether the whole effort survives. Handing someone a markdown table to fill in does not survive contact with a real week.

golden-forge does two things, both aimed at that gap.

## 1. Turn annotation into clicking, not typing

`goldenforge.labeler` takes your candidate examples plus a rubric and emits a **single self contained HTML file**. No server, no build step, no dependencies. Open it in a browser and every example is one screen: the input, the model output rendered as the user would see it, and the rubric as radio buttons.

Design decisions that came out of actually using this, not from a spec:

| Decision | Why |
|---|---|
| Rubric is inlined into the tool | An annotator who has to switch to a spec document to remember what "3" means will drift within twenty examples |
| Every keystroke autosaves to localStorage | Losing an hour of annotation once will end the project |
| Export is a JSON blob you paste back | No upload, no account, no network. The data never leaves the machine |
| Hard failure buckets are filtered out before annotation | Fabricated numbers and authorization leaks are binary, not scored. Sending them to a human wastes the scarce resource |
| Stable examples sort first, live samples last | Annotators calibrate on clear cases before they hit ambiguous ones. Sorting randomly gets you a ruler that changes length halfway through |

## 2. Tell judge variance apart from system variance

When an eval verdict flips between runs, the instinct is to tighten the rubric. That is right about half the time and actively harmful the other half.

`goldenforge.variance` runs each case `M` times and reads the judge's own reasoning across runs:

- Reasoning describes **the same output** but assigns different scores, then the judge is unstable. Tighten the rubric.
- Reasoning describes **different outputs**, then the system under test is unstable. The rubric is fine, and tightening it hides the real defect.

A single run of a flaky case tells you nothing. The default is majority of three.

## Install

```bash
pip install -e .
```

## Quick start

```bash
python examples/demo.py
open examples/label_tool.html
```

## Status

Extracted from a production LLM pipeline where it backs 171 golden cases across five eval suites. The extraction removed the business domain, not the machinery.

MIT.
