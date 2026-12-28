"""Command-line interface for GigPay.

Usage:
    python cli.py --example
    python cli.py --list
    python cli.py --gig GP-004
    python cli.py --fee 200000
    python cli.py --dispute GP-007
    python cli.py --reputation
    python cli.py --interactive
    python cli.py --example --json

Run without arguments to be prompted interactively.

All gigs, users, amounts and histories are fictional DEMO data.
No real money moves, no payment provider is contacted, and no
real escrow is held — this is a demonstration of how an escrow
flow would work.
"""

from __future__ import annotations

import argparse
import json
import sys

from checker import (
    DEMO_LEDGER,
    DEMO_USERS,
    STATE_LABELS,
    assess_dispute,
    calculate_fee,
    create_gig,
    deliver_milestone,
    format_money,
    fund_gig,
    ledger_summary,
    release_gig,
    reputation_score,
    resolve_dispute,
    start_work,
)

DEMO_DISPUTE_EVIDENCE = {
    "delivery_proof": False,
    "work_matches_brief": False,
    "milestones_met": 0,
    "days_late": 5,
    "client_replied": True,
    "client_confirmed_part": False,
}


def _print_gig(gig) -> None:
    print(f"\n{gig.gig_id} — {gig.title} [{gig.state}]")
    print(f"  Client: {gig.client}")
    print(f"  Freelancer: {gig.freelancer}")
    print(f"  Amount: {format_money(gig.amount_ngn)}")
    print(f"  Held in escrow: {format_money(gig.held_ngn)} "
          f"| Released to freelancer: "
          f"{format_money(gig.released_ngn)} "
          f"| Fees taken: {format_money(gig.fees_ngn)} "
          f"| Refunded to client: {format_money(gig.refunded_ngn)}")
    print(f"  State: {STATE_LABELS[gig.state]}")
    for index, milestone in enumerate(gig.milestones, start=1):
        print(f"  Milestone {index}: {milestone.title} — "
              f"{format_money(milestone.amount_ngn)} "
              f"[{milestone.status}]")
    if gig.dispute is not None:
        print(f"  Dispute (raised by {gig.dispute.raised_by}): "
              f"{gig.dispute.reason}")
        if gig.dispute.assessment is not None:
            a = gig.dispute.assessment
            print(f"    Assessment: freelancer "
                  f"{a['freelancer_share_percent']}% / client "
                  f"{a['client_share_percent']}% — "
                  f"{a['suggestion']}")
        if gig.dispute.resolution is not None:
            print(f"    Resolution: {gig.dispute.resolution}")
    if gig.history:
        print("  History:")
        for event in gig.history:
            print(f"    - {event}")


def _print_ledger(gigs) -> None:
    summary = ledger_summary(gigs)
    print("\nGigPay demo ledger (DEMO data — fictional gigs only)")
    print("=" * 64)
    print(f"Total gigs: {summary['total_gigs']} | "
          f"Total value: {format_money(summary['total_value_ngn'])}")
    print("By state: " + ", ".join(
        f"{state} {count}"
        for state, count in summary["by_state"].items()
    ))
    print(f"Held in escrow: {format_money(summary['held_ngn'])} | "
          f"Released: {format_money(summary['released_ngn'])} | "
          f"Fees taken: {format_money(summary['fees_ngn'])} | "
          f"Refunded: {format_money(summary['refunded_ngn'])}")
    for gig in gigs:
        _print_gig(gig)


def _print_fee(amount: int) -> None:
    split = calculate_fee(amount)
    print(f"\nFee calculation for {format_money(amount)} (DEMO 5% fee)")
    print("=" * 64)
    print(f"  Amount released from escrow: "
          f"{format_money(split['amount_ngn'])}")
    print(f"  Platform fee (5%): "
          f"{format_money(split['fee_ngn'])}")
    print(f"  Freelancer receives: "
          f"{format_money(split['freelancer_receives_ngn'])}")
    print("  The client paid the agreed amount in full — the fee "
          "is taken from the release, never added on top.")


def _print_assessment(gig, evidence: dict) -> dict:
    assessment = assess_dispute(gig, evidence)
    print(f"\nDispute assessment for {gig.gig_id} — {gig.title} "
          "(DEMO evidence)")
    print("=" * 64)
    print(f"  Held in escrow: {format_money(assessment['held_ngn'])}")
    print(f"  Freelancer points: {assessment['freelancer_points']} | "
          f"Client points: {assessment['client_points']}")
    for reason in assessment["reasons"]:
        print(f"  - {reason}")
    print(f"  Suggested split: freelancer "
          f"{assessment['freelancer_share_percent']}% "
          f"({format_money(assessment['freelancer_amount_ngn'])}) / "
          f"client {assessment['client_share_percent']}% "
          f"({format_money(assessment['client_amount_ngn'])})")
    print(f"  {assessment['suggestion']}")
    print("  This is a suggestion for a human mediator, not a "
          "ruling — it cannot enforce anything.")
    return assessment


def _print_reputation() -> None:
    print("\nTrust / reputation scores (DEMO history — fictional users)")
    print("=" * 64)
    for user in DEMO_USERS:
        result = reputation_score(user)
        print(f"\n  {result['name']} ({result['role']}) — "
              f"{result['score']}/100 [{result['band']}]")
        print(f"    {result['explanation']}")


def _example() -> None:
    """The DEMO example: a full gig lifecycle, a fee, a dispute
    assessment and the reputation scores."""
    print("GigPay — escrow for gigs (DEMO data)")
    print("Freelancers do the work and never get paid; clients pay "
          "upfront and get nothing. Here is how escrow fixes both.")
    print("No real money moves in this demo — every gig, user and "
          "amount below is fictional.")

    # 1. A gig walks the whole lifecycle.
    gig = create_gig(
        "GP-DEMO", "Design a flyer for a bake sale",
        "Mrs. Funke A. (DEMO client)",
        "Adaeze O. (DEMO freelancer)", 100_000,
        [("Draft flyer", 50_000), ("Final print-ready flyer", 50_000)],
    )
    print("\n--- 1. A gig through the escrow lifecycle ---")
    _print_gig(gig)
    fund_gig(gig)
    print("\nClient funds escrow — the money is held, not paid out:")
    _print_gig(gig)
    start_work(gig)
    deliver_milestone(gig, 0)
    deliver_milestone(gig, 1)
    print("\nFreelancer delivers both milestones:")
    _print_gig(gig)
    split = release_gig(gig)
    print("\nClient confirms delivery — money releases:")
    print(f"  Released: {format_money(split['amount_ngn'])} | "
          f"Fee (5%): {format_money(split['fee_ngn'])} | "
          f"Freelancer receives: "
          f"{format_money(split['freelancer_receives_ngn'])}")
    _print_gig(gig)

    # 2. The fee, on its own.
    _print_fee(200_000)

    # 3. A dispute, assessed from the evidence.
    print("\n--- 2. A dispute, assessed from the evidence ---")
    disputed = next(g for g in DEMO_LEDGER if g.gig_id == "GP-007")
    _print_gig(disputed)
    assessment = _print_assessment(disputed, DEMO_DISPUTE_EVIDENCE)
    resolved = resolve_dispute(disputed, assessment)
    print(f"\n  Resolution applied: {resolved['outcome']}")
    print(f"  New state: {resolved['new_state']}")

    # 4. Reputation scores.
    print("\n--- 3. Trust / reputation scores ---")
    _print_reputation()

    # 5. The demo ledger.
    print("\n--- 4. The demo ledger ---")
    _print_ledger(DEMO_LEDGER)
    print("\nAll data above is fictional DEMO data. GigPay cannot "
          "hold or move real money and cannot enforce a real "
          "contract.")


def _gig_json(gig) -> dict:
    return {
        "gig_id": gig.gig_id,
        "title": gig.title,
        "client": gig.client,
        "freelancer": gig.freelancer,
        "amount_ngn": gig.amount_ngn,
        "state": gig.state,
        "held_ngn": gig.held_ngn,
        "released_ngn": gig.released_ngn,
        "fees_ngn": gig.fees_ngn,
        "refunded_ngn": gig.refunded_ngn,
        "milestones": [
            {"title": m.title, "amount_ngn": m.amount_ngn,
             "status": m.status}
            for m in gig.milestones
        ],
        "dispute": (
            {
                "raised_by": gig.dispute.raised_by,
                "reason": gig.dispute.reason,
                "assessment": gig.dispute.assessment,
                "resolution": gig.dispute.resolution,
            }
            if gig.dispute is not None else None
        ),
        "history": gig.history,
        "demo": True,
    }


def _ledger_json(gigs) -> dict:
    summary = ledger_summary(gigs)
    return {
        "demo": True,
        "summary": summary,
        "gigs": [_gig_json(g) for g in gigs],
    }


def _ask(prompt: str) -> str:
    return input(prompt).strip()


def _interactive() -> None:
    print("GigPay — escrow for gigs (DEMO data — fictional gigs "
          "only)\n")
    print("What do you want to do?")
    print("  1. See the demo ledger")
    print("  2. Look up one gig")
    print("  3. Calculate the 5% fee on an amount")
    print("  4. Assess a dispute (GP-007, demo evidence)")
    print("  5. See trust / reputation scores")
    print("  6. Walk a new gig through the lifecycle")
    choice = _ask("Choose 1-6: ")
    if choice == "1":
        _print_ledger(DEMO_LEDGER)
    elif choice == "2":
        gig_id = _ask("Gig ID (e.g. GP-004): ").upper()
        gig = next((g for g in DEMO_LEDGER if g.gig_id == gig_id),
                   None)
        if gig is None:
            print(f"Error: no DEMO gig with ID {gig_id!r}. "
                  f"Try one of: "
                  + ", ".join(g.gig_id for g in DEMO_LEDGER) + ".")
            raise SystemExit(2)
        _print_gig(gig)
    elif choice == "3":
        raw = _ask("Amount in naira (e.g. 200000): ")
        try:
            amount = int(raw)
        except ValueError:
            print(f"Error: {raw!r} is not a whole number of naira.")
            raise SystemExit(2) from None
        try:
            _print_fee(amount)
        except ValueError as exc:
            print(f"Error: {exc}")
            raise SystemExit(2) from exc
    elif choice == "4":
        gig = next(g for g in DEMO_LEDGER if g.gig_id == "GP-007")
        _print_gig(gig)
        _print_assessment(gig, DEMO_DISPUTE_EVIDENCE)
    elif choice == "5":
        _print_reputation()
    elif choice == "6":
        title = _ask("Gig title: ") or "Demo gig"
        raw = _ask("Amount in naira (e.g. 100000): ")
        try:
            amount = int(raw)
        except ValueError:
            print(f"Error: {raw!r} is not a whole number of naira.")
            raise SystemExit(2) from None
        gig = create_gig(
            "GP-YOU", title,
            "You (DEMO client)", "Adaeze O. (DEMO freelancer)",
            amount, [("Whole gig", amount)],
        )
        fund_gig(gig)
        start_work(gig)
        deliver_milestone(gig, 0)
        split = release_gig(gig)
        print(f"\nWalked through: CREATED -> FUNDED -> IN_PROGRESS "
              f"-> DELIVERED -> RELEASED.")
        print(f"Freelancer receives "
              f"{format_money(split['freelancer_receives_ngn'])} "
              f"after a {format_money(split['fee_ngn'])} fee.")
        _print_gig(gig)
    else:
        print(f"Error: choose 1-6, got {choice!r}.")
        raise SystemExit(2)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="GigPay — escrow for gigs (DEMO data). The "
                    "client pays into escrow, money releases on "
                    "delivery, disputes are assessed from the "
                    "evidence. No real money moves."
    )
    parser.add_argument("--example", action="store_true",
                        help="Run the built-in DEMO example: a gig "
                             "through the lifecycle, a fee, a dispute "
                             "assessment, reputation scores, the ledger")
    parser.add_argument("--list", action="store_true",
                        help="Show the demo ledger of fictional gigs")
    parser.add_argument("--gig",
                        help="Show one DEMO gig by ID (e.g. GP-004)")
    parser.add_argument("--fee", type=int,
                        help="Calculate the 5% demo fee on an amount "
                             "in naira (e.g. 200000)")
    parser.add_argument("--dispute",
                        help="Assess the dispute on one DEMO gig by "
                             "ID (e.g. GP-007)")
    parser.add_argument("--reputation", action="store_true",
                        help="Show trust / reputation scores for the "
                             "DEMO users")
    parser.add_argument("--interactive", action="store_true",
                        help="Choose what to do interactively")
    parser.add_argument("--json", action="store_true",
                        help="Print the result as JSON (with --list "
                             "or --gig)")
    args = parser.parse_args(argv)

    if args.example:
        _example()
        return 0
    if args.interactive or len(sys.argv) == 1:
        _interactive()
        return 0
    if args.list:
        if args.json:
            print(json.dumps(_ledger_json(DEMO_LEDGER), indent=2))
        else:
            _print_ledger(DEMO_LEDGER)
        return 0
    if args.gig:
        gig_id = args.gig.upper()
        gig = next((g for g in DEMO_LEDGER if g.gig_id == gig_id),
                   None)
        if gig is None:
            print(f"Error: no DEMO gig with ID {gig_id!r}. Try one "
                  f"of: "
                  + ", ".join(g.gig_id for g in DEMO_LEDGER) + ".")
            return 2
        if args.json:
            print(json.dumps(_gig_json(gig), indent=2))
        else:
            _print_gig(gig)
        return 0
    if args.fee is not None:
        try:
            _print_fee(args.fee)
        except ValueError as exc:
            print(f"Error: {exc}")
            return 2
        return 0
    if args.dispute:
        gig_id = args.dispute.upper()
        gig = next((g for g in DEMO_LEDGER if g.gig_id == gig_id),
                   None)
        if gig is None:
            print(f"Error: no DEMO gig with ID {gig_id!r}.")
            return 2
        if gig.state != "DISPUTED":
            print(f"Error: {gig_id} is {gig.state}, not DISPUTED — "
                  "there is no live dispute to assess.")
            return 2
        _print_gig(gig)
        _print_assessment(gig, DEMO_DISPUTE_EVIDENCE)
        return 0
    if args.reputation:
        _print_reputation()
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
