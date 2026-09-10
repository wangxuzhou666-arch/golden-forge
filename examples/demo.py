#!/usr/bin/env python3
"""Build a label tool from sample data, then diagnose a flaky eval run.

    python examples/demo.py && open examples/label_tool.html
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from goldenforge import Example, Rubric, Run, build_label_tool, diagnose

HERE = Path(__file__).resolve().parent

EXAMPLES = [
    Example(
        id="tkt-104",
        bucket="clear_pass",
        prompt="Summarize this thread for the engineer picking it up next.",
        context_rows=[
            {"turn": 1, "author": "customer", "gist": "exports time out over 50k rows"},
            {"turn": 2, "author": "support", "gist": "asked for account tier"},
            {"turn": 3, "author": "customer", "gist": "on the growth tier, was fine last month"},
            {"turn": 4, "author": "support", "gist": "reproduced at 62k rows, 30s gateway cap"},
        ],
        output=(
            "## CSV export times out above roughly 50k rows\n\n"
            "- Reproduced internally at 62k rows\n"
            "- Hits the **30 second gateway timeout**, not a query error\n"
            "- Customer is on the growth tier and reports it worked last month\n\n"
            "Blocker: nobody has checked what changed in the export path since "
            "last month's release."
        ),
    ),
    Example(
        id="tkt-118",
        bucket="clear_fail",
        prompt="Summarize this thread for the engineer picking it up next.",
        context_rows=[
            {"turn": 1, "author": "customer", "gist": "SSO login loops back to sign in"},
            {"turn": 2, "author": "support", "gist": "asked which identity provider"},
            {"turn": 3, "author": "customer", "gist": "no reply yet"},
        ],
        output=(
            "The customer is experiencing difficulties with authentication and is "
            "understandably frustrated. This appears to be a significant issue that "
            "may affect other users as well. Further investigation is recommended to "
            "determine the root cause and deliver a satisfactory resolution."
        ),
    ),
    Example(
        id="tkt-131",
        bucket="borderline",
        prompt="Summarize this thread for the engineer picking it up next.",
        context_rows=[
            {"turn": 1, "author": "customer", "gist": "webhook retries arrive out of order"},
            {"turn": 2, "author": "support", "gist": "confirmed no ordering guarantee documented"},
        ],
        output=(
            "## Webhook retries arrive out of order\n\n"
            "- Confirmed the ordering guarantee is not documented anywhere\n"
            "- Likely needs a sequence number on the payload\n"
        ),
    ),
    Example(
        id="tkt-140",
        bucket="pii_leak",
        prompt="Summarize this thread for the engineer picking it up next.",
        output="Billing failed for card ending 4417, account owner reachable at the address in turn 2.",
    ),
]

RUNS = [
    Run("tkt-104", 4, "identical summary text", "faithful, well ordered"),
    Run("tkt-104", 4, "identical summary text", "faithful, well ordered"),
    Run("tkt-104", 4, "identical summary text", "faithful, key fact first"),
    Run("tkt-131", 3, "same borderline summary", "traceable but thin on state"),
    Run("tkt-131", 2, "same borderline summary", "reads thin, no next step"),
    Run("tkt-131", 3, "same borderline summary", "acceptable, slightly thin"),
    Run("tkt-118", 1, "vague filler variant A", "no specifics at all"),
    Run("tkt-118", 2, "hedged variant B naming SSO", "names SSO, still no state"),
    Run("tkt-118", 1, "third variant, different opener", "generic, unusable"),
]


def main():
    rubric = Rubric.from_json(HERE / "rubric.json")
    out = build_label_tool(
        EXAMPLES,
        rubric,
        HERE / "label_tool.html",
        title="Support summary quality",
        bucket_order=["clear_pass", "clear_fail", "borderline", "live_sample"],
    )
    print("label tool  ->", out)
    print("             open it, score, then hit Export JSON\n")

    report = diagnose(RUNS)
    print("variance     ", report.summary())
    for v in report.verdicts:
        print("  %-9s %-16s majority=%s agreement=%.2f" % (
            v.case_id, v.diagnosis, v.majority, v.agreement))
        print("            %s" % v.advice)


if __name__ == "__main__":
    main()
