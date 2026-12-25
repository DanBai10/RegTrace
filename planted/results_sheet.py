"""One results sheet for all planted bugs, made from the bisect and AI results. No Docker and no AI needed.

    python -m planted.results_sheet

Reads planted/answers.json (what each bug is), planted/bisect_results.json (triage and the guilty commit),
planted/ai_results.json and planted/ai_review.json (the AI explanation and a person's judgement of it).
Writes docs/RESULTS.md. To refresh the numbers, run the bisect and AI scripts first, then this one.
"""
import json
from pathlib import Path

from planted import score_ai, score_bisect

HERE = Path(__file__).resolve().parent
REPORT = HERE.parent / "docs" / "RESULTS.md"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load() -> tuple[list[dict], dict, dict, dict]:
    """(bugs, bisect scores by ID, AI scores by ID, review by ID)."""
    bugs = load_json(score_bisect.ANSWERS)
    bisect = {row["id"]: score_bisect.Score(**row) for row in load_json(score_bisect.RESULTS)}
    ai = {row["id"]: score_ai.Score(**row) for row in load_json(score_ai.RESULTS)}
    review = load_json(score_ai.REVIEW)
    return bugs, bisect, ai, review


def verdict(review_text: str) -> str:
    """The first word a person wrote: yes, partly or no."""
    return review_text.split(":", 1)[0].strip().lower() if review_text else "not checked"


def yes(flag: bool) -> str:
    return "yes" if flag else "**no**"


def sheet(bugs: list[dict], bisect: dict, ai: dict, review: dict) -> str:
    real = [b for b in bugs if b["triage"] == "REAL"]
    others = [b for b in bugs if b["triage"] != "REAL"]
    found = [b for b in real if bisect[b["id"]].all_right]
    verdicts = [verdict(review.get(b["id"], "")) for b in real]
    to_message = [bisect[b["id"]].seconds + ai[b["id"]].seconds for b in real]

    def count(group, test) -> str:
        return f"{sum(1 for b in group if test(b))}/{len(group)}"

    lines = [
        "# Results on the planted bugs",
        "",
        "Made by `python -m planted.results_sheet` from the bisect results (planted/bisect_results.json) and the AI results "
        "(planted/ai_results.json). What each bug is: planted/answers.json.",
        f"{len(bugs)} planted bugs in library-app: {len(real)} real bugs, "
        + ", ".join(f"{b['id']} {b['triage'].lower().replace('_', ' ')}" for b in others) + ".",
        "",
        "## What a student gets",
        "",
        "| Measure | Result | Comes from |",
        "| --- | --- | --- |",
        f"| Real failures told apart from flaky and environment ones | {count(bugs, lambda b: bisect[b['id']].triage_right)} | triage |",
        f"| Nobody blamed for a flaky or environment failure | {count(others, lambda b: bisect[b['id']].culprit is None)} | triage |",
        f"| Right guilty commit and author, confirmed 3/3 | {len(found)}/{len(real)} | bisector |",
        f"| Right bug type on the case | {count(real, lambda b: ai[b['id']].type_right)} | rules, then AI |",
        f"| Right function named | {count(real, lambda b: ai[b['id']].function_right)} | AI |",
        f"| AI answer shown (passed the verifier) | {count(real, lambda b: ai[b['id']].usable)} | verifier |",
        f"| Explanation fully right (judged by a person) | {verdicts.count('yes')}/{len(real)} "
        f"(partly {verdicts.count('partly')}, wrong {verdicts.count('no')}) | AI (prompt {score_ai.explainer.PROMPT_VERSION}) |",
        f"| Time from the failing commit to the explanation | about {sum(to_message) / len(to_message):.0f} s "
        f"(at most {max(to_message):.0f} s) | triage, bisect and AI added up |",
        "",
        "The time does not include the first test run that finds the failure, waiting for the next poll (up to "
        "60 s) or sending the Discord message.",
        "",
        "## Each bug",
        "",
        "| Bug | Expected | Triage | Guilty commit and author | Bug type on case | Function | Explanation "
        "| Triage and bisect s | AI s | What the bug is |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for b in bugs:
        f6 = bisect[b["id"]]
        if b["triage"] == "REAL":
            l7 = ai[b["id"]]
            commit = yes(f6.all_right)
            bug_type = f"{l7.final_type} ({'right' if l7.type_right else '**wrong**'})"
            function, explanation, ai_seconds = yes(l7.function_right), verdict(review.get(b["id"], "")), f"{l7.seconds:.0f}"
        else:
            commit = "nobody blamed" if f6.culprit is None else "**someone blamed**"
            bug_type = function = explanation = ai_seconds = "-"  # these cases never reach the AI
        lines.append(f"| {b['id']} | {b['triage']} | {yes(f6.triage_right)} | {commit} | {bug_type} | {function} "
                     f"| {explanation} | {f6.seconds:.0f} | {ai_seconds} | {b['about']} |")

    lines += [
        "",
        "## What the results mean",
        "",
        "- The facts are always right on these bugs: triage, the guilty commit and its author come from really "
        "running the tests, never from the AI.",
        f"- The AI explanation is fully right in {verdicts.count('yes')} of {len(real)} bugs and partly right in "
        f"{verdicts.count('partly')} more, with a small local model (1.5B). The verifier checks every answer before it is shown.",
        f"- Bug type: the rules alone get {count(real, lambda b: ai[b['id']].rule_type == b['bug_type'])} right. "
        "When no rule fits, the AI chooses.",
        "- The prompt was tuned on 5 bugs (P01, P03, P05, P06, P09). The other 5 are the test set.",
        "- P11 is random by design, so the test is run 5 times on each side before anyone is blamed.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    REPORT.write_text(sheet(*load()), encoding="utf-8")
    print(f"Written {REPORT.relative_to(HERE.parent)}")


if __name__ == "__main__":
    main()
