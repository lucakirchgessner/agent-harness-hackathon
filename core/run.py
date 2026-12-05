from __future__ import annotations

import argparse
from typing import Any

from pipeline import STEPS, run


def _show_progress(state: dict[str, Any]) -> None:
    completed = {item["step"] for item in state["progress"] if item["status"] == "completed"}
    print("\nFortschritt")
    for number, name in STEPS.items():
        mark = "x" if number in completed else " "
        print(f"[{mark}] {number}. {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the shared eight-step agent harness.")
    parser.add_argument("usecase", help="Path to config folder, e.g. usecases/uc1_sales")
    parser.add_argument("user_request", nargs="?", help="Question or task in natural language")
    parser.add_argument("--offline", action="store_true", help="Test the pipeline without model calls")
    args = parser.parse_args()
    request = args.user_request or input("Was soll der Agent tun? ").strip()
    if not request:
        parser.error("Eine natürliche Sprach-Anfrage ist erforderlich.")

    state = run(args.usecase, request, offline=args.offline)
    while state["status"] == "needs_input":
        _show_progress(state)
        answers = {}
        for question in state["questions"]:
            answers[question] = input(f"\nRückfrage: {question}\nAntwort (leer = weiterhin offen): ").strip()
        state = run(args.usecase, request, state=state, answers=answers, offline=args.offline)

    if state["status"] == "needs_confirmation":
        _show_progress(state)
        mission = state["mission"]
        print(f"\nAuftrag: {mission['plan_summary']}")
        for item in mission.get("plan_steps", []):
            print(f"- {item}")
        if state.get("assumptions"):
            for item in state["assumptions"]:
                print(f"- Annahme: {item['assumption']} ({item['reason']})")
        if state.get("flags"):
            print(f"\nDatenhinweise: {len(state['flags'])}")
            for flag in state["flags"]:
                print(f"- {flag['severity'].upper()} {flag['type']} {flag['file']} {flag['row_ids']}: {flag['detail']}")
        if input("\nBestätigen und ausführen? [j/N] ").strip().lower() not in {"j", "ja", "y", "yes"}:
            print("Abgebrochen; die Analyse wurde nicht ausgeführt.")
            return
        state = run(args.usecase, request, state=state, confirmed=True, offline=args.offline)

    _show_progress(state)
    if state["status"] == "completed":
        print(f"\nHandover: {state['handover_path']}")
    elif state["status"] == "quality_failed":
        print("\nQuality Gate fehlgeschlagen; Ergebnis ist rot markiert und nicht freigegeben.")
        print(f"Handover: {state['handover_path']}")
    elif state["status"] == "needs_input":
        print("\nOffene Rückfragen: " + "; ".join(state["questions"]))


if __name__ == "__main__":
    main()