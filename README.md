# golden-forge

[![CI](https://github.com/wangxuzhou666-arch/golden-forge/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/wangxuzhou666-arch/golden-forge/actions/workflows/ci.yml?query=branch%3Amain)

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

## What the demo prints

`examples/demo.py` runs both halves on four synthetic support ticket summaries. Its output, with the file path shortened:

```text
label tool  -> examples/label_tool.html
             open it, score, then hit Export JSON

variance      stable 1/3 | judge_variance 1/3 | system_variance 1/3
  tkt-104   stable           majority=4 agreement=1.00
            Scores agree across runs. Nothing to fix.
  tkt-131   judge_variance   majority=3 agreement=0.67
            Same output scored differently. The judge is unstable. Tighten the rubric level text until two adjacent levels cannot both apply.
  tkt-118   system_variance  majority=1 agreement=0.67
            The system produced 3 different outputs. The rubric is not the problem, and tightening it would hide a real defect. Fix the system prompt or decoding parameters first.
```

Four examples go in and the label tool shows three. `tkt-140` is in the `pii_leak` bucket, which the rubric lists as a hard failure, so it is counted and kept out of annotation. The other three appear in the order clear pass, clear fail, borderline.

`tkt-131` and `tkt-118` both agree with themselves only 0.67 of the time, and they need opposite fixes. For `tkt-131` the judge saw the same summary three times and still scored it 3, 2, 3, so the rubric is what needs work. For `tkt-118` the system wrote three different summaries, and tightening the rubric would only hide that.

## Tests

```bash
python -m unittest discover -s tests
```

Standard library only. CI runs the tests and the demo on Python 3.9 through 3.14.

## Limits

- Outputs are compared as exact strings. Two outputs that differ only in whitespace count as different, so a judge problem can show up as system variance. Normalize outputs before you build `Run` objects if your system's formatting drifts.
- When both the system and the judge vary on a case, it is reported as system variance. Fix the system first, then measure the judge again.
- Scores stay in the browser's localStorage until you export them. A different browser or cleared site data starts empty, so export at the end of each session.

## Status

Extracted from a production LLM pipeline where it backs 171 golden cases across five eval suites. The extraction removed the business domain, not the machinery.

MIT.
