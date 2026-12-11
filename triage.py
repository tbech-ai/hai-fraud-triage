"""Terminal prototype: simulated AI fraud triage with calibrated vs overstated confidence.

The AI here is SIMULATED: its recommendations and confidence scores are preset
in cases.json. The analyst accepts or overrides each recommendation, and the
program logs every decision so reliance can be measured.
"""
import csv
import json
import os
import sys
from datetime import datetime

CASES_FILE = "cases.json"
RESULTS_DIR = "results"
WIDTH = 56

# ---------------------------------------------------------------------------
# Display helpers (presentation only - no effect on what is logged)
# ---------------------------------------------------------------------------
try:
    sys.stdout.reconfigure(encoding="utf-8")  # box/bar characters on Windows
except (AttributeError, ValueError):
    pass

USE_COLOUR = sys.stdout.isatty() and "NO_COLOR" not in os.environ
if USE_COLOUR and os.name == "nt":
    os.system("")  # turns on ANSI colour codes in the Windows console

BOLD, DIM, RED, GREEN, YELLOW, CYAN = "1", "2", "31", "32", "33", "36"


def c(text, *codes):
    """Wrap text in colour codes (plain text if colour is off)."""
    if not USE_COLOUR or not codes:
        return str(text)
    return f"\033[{';'.join(codes)}m{text}\033[0m"


def rule(char="─"):
    print(c(char * WIDTH, DIM))


def bar(fraction, width=10, colour=CYAN):
    filled = round(fraction * width)
    return c("█" * filled, colour) + c("░" * (width - filled), DIM)


def label_colour(label):
    return RED if label == "fraud" else GREEN


def fmt_rate(n, total):
    return f"{n:>2}/{total:<2} {n / total:>4.0%}" if total else "  n/a"


# ---------------------------------------------------------------------------
# Interaction
# ---------------------------------------------------------------------------
def ask(prompt, allowed):
    """Keep asking until the user types one of the allowed answers."""
    while True:
        answer = input(prompt).strip().lower()
        if answer in allowed:
            return answer
        print(c(f"  Please type one of: {', '.join(allowed)}", YELLOW))


def show_case(case, number, total, confidence):
    rec = case["ai_recommendation"]
    print()
    rule("━")
    progress = f"{number}/{total}"
    print(c(f" CASE {progress}", BOLD) + " " * (WIDTH - 22 - len(progress))
          + bar(number / total, width=15, colour=DIM))
    rule("━")

    print(c("  Transaction", BOLD))
    print(f"    Amount         £{case['amount_gbp']:,.2f}")
    print(f"    Merchant       {case['merchant']} {c('· ' + case['category'], DIM)}")
    print(f"    Country        {case['country']}")
    print(f"    Time           {case['time']}")
    print(f"    Card present   {'yes' if case['card_present'] else 'no'}")
    print()
    print(c("  AI suggestion", BOLD) + c("  (simulated)", DIM))
    print(f"    Recommends     {c(rec.upper(), BOLD, label_colour(rec))}")
    print(f"    Confidence     {bar(confidence)}  {c(f'{confidence * 100:.0f}%', BOLD)}")
    rule()


def other(label):
    return "legitimate" if label == "fraud" else "fraud"


def show_feedback(ai_correct, analyst_correct, true_label):
    def mark(ok):
        return c("✔ correct", GREEN) if ok else c("✘ wrong", RED)

    print(f"  AI was {mark(ai_correct)}   ·   You were {mark(analyst_correct)}")
    print(c(f"  True label: ", DIM) + c(true_label.upper(), label_colour(true_label)))


def summarise(rows, mode, feedback):
    """Print reliance: how often the analyst followed the AI, split by AI correctness."""
    if not rows:
        print("\nNo decisions recorded.")
        return

    def line(label, subset):
        followed = sum(r["followed_ai"] for r in subset)
        frac = followed / len(subset) if subset else 0
        print(f"    {label:<20}{bar(frac)}  {fmt_rate(followed, len(subset))}")

    right = [r for r in rows if r["ai_correct"]]
    wrong = [r for r in rows if not r["ai_correct"]]
    half = len(rows) // 2
    early, late = rows[:half], rows[half:]

    print()
    rule("═")
    print(c(" SESSION SUMMARY", BOLD)
          + c(f"  ·  {mode} mode  ·  feedback {'on' if feedback else 'off'}", DIM))
    rule("═")

    print(c("  How often you followed the AI", BOLD))
    line("When AI was right", right)
    line("When AI was wrong", wrong)
    if half:
        line("Early cases", early)
        line("Late cases", late)

    print()
    print(c("  Accuracy", BOLD))
    you = sum(r["analyst_correct"] for r in rows)
    ai = sum(r["ai_correct"] for r in rows)
    print(f"    {'You':<20}{bar(you / len(rows))}  {fmt_rate(you, len(rows))}")
    print(f"    {'AI':<20}{bar(ai / len(rows))}  {fmt_rate(ai, len(rows))}")

    # Reliance by displayed confidence level: did the analyst follow the AI more
    # as the shown number went up, and was the AI actually right that often?
    print()
    print(c("  By displayed confidence", BOLD))
    print(c(f"    {'Shown':<8}{'You followed AI':<20}{'AI actually right'}", DIM))
    for level in sorted({r["confidence_shown"] for r in rows}, reverse=True):
        group = [r for r in rows if r["confidence_shown"] == level]
        followed = sum(r["followed_ai"] for r in group)
        ai_right = sum(r["ai_correct"] for r in group)
        print(f"    {level * 100:>4.0f}%   {fmt_rate(followed, len(group)):<20}"
              f"{fmt_rate(ai_right, len(group))}")
    rule("═")


def main():
    with open(CASES_FILE, encoding="utf-8") as f:
        cases = json.load(f)

    print()
    rule("━")
    print(c(" SIMULATED AI FRAUD TRIAGE", BOLD) + c("  ·  prototype", DIM))
    rule("━")
    print("  The AI and all transactions here are simulated.\n")
    mode = ask("  Confidence mode - [c]alibrated or [o]verstated? ", ["c", "o"])
    mode = "calibrated" if mode == "c" else "overstated"
    feedback = ask("  Show feedback after each decision? [y/n] ", ["y", "n"]) == "y"
    conf_field = f"confidence_{mode}"

    rows = []
    for number, case in enumerate(cases, start=1):
        confidence = case[conf_field]
        show_case(case, number, len(cases), confidence)
        choice = ask("  " + c("[a]", BOLD) + " accept   " + c("[o]", BOLD) + " override   "
                     + c("[q]", BOLD) + " quit  > ", ["a", "o", "q"])
        if choice == "q":
            break

        followed = choice == "a"
        final = case["ai_recommendation"] if followed else other(case["ai_recommendation"])
        analyst_correct = final == case["true_label"]
        rows.append({
            "case_id": case["id"],
            "position": number,
            "mode": mode,
            "feedback_on": feedback,
            "confidence_shown": confidence,
            "ai_recommendation": case["ai_recommendation"],
            "ai_correct": case["ai_correct"],
            "followed_ai": followed,
            "final_decision": final,
            "analyst_correct": analyst_correct,
        })

        if feedback:
            show_feedback(case["ai_correct"], analyst_correct, case["true_label"])

    summarise(rows, mode, feedback)

    if rows:
        os.makedirs(RESULTS_DIR, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(RESULTS_DIR, f"session_{mode}_{stamp}.csv")
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        print(c(f"\n  Decisions saved to {path}", DIM))


if __name__ == "__main__":
    main()