"""GigPay — escrow for gigs (DEMO data).

The problem this tool demonstrates: freelancers do the work and never
get paid; clients pay upfront and get nothing. GigPay is the outline
of an escrow flow that fixes both sides at once — the client pays
into escrow first, the money only releases when the work is
delivered, and a dispute flow settles it when the two sides disagree.

What this tool does:
  1. Creates a gig (title, amount, client, freelancer, milestones)
     and walks it through the escrow lifecycle:
     CREATED -> FUNDED -> IN_PROGRESS -> DELIVERED -> RELEASED,
     with DISPUTED -> RESOLVED (or REFUNDED) as the dispute branch.
  2. Releases money milestone by milestone on delivery
     confirmation, so a freelancer is paid for the work that is
     actually done.
  3. Calculates the fee transparently: a demo 5% platform fee,
     deducted from the escrowed amount when money is released.
     The client pays the agreed amount, the freelancer receives
     95% of it, and the 5% fee is shown on every release.
  4. Assesses a dispute from the demo evidence — delivery proof,
     messages, milestones met, whether the work matches the brief,
     and how late it was — and suggests a fair split of the
     escrowed money, explaining every factor that moved the split.
  5. Shows a demo ledger of fictional gigs in every state, and a
     trust/reputation score for fictional freelancers and clients
     worked out from their demo history.

What it does NOT do: there is no real escrow here. No real money
moves, no payment provider is contacted, no contract is enforced,
and no real person, platform or company is named. Every gig, user,
amount and history entry in the built-in ledger is fictional and
labelled DEMO. This is a demonstration/outline of how an escrow
flow would work, not a working payment service.

Money (explained in full in ``calculate_fee`` and ``format_money``):
  fee            = 5% of the amount being released (rounded to the
                   nearest whole naira)
  freelancer gets = amount released - fee
  client paid      = the agreed gig amount, nothing more

  Example: a ₦200,000 gig releases in full.
  Fee = 5% of ₦200,000 = ₦10,000. Freelancer receives ₦190,000.

  US-dollar figures use a fixed DEMO rate of ₦1,500 = $1, shown
  only as a rough guide. It is not a live exchange rate.

Dispute assessment (explained in full in ``assess_dispute``):
  Each side earns points from the evidence, and the suggested split
  of the escrowed money follows the points:
    freelancer points: delivery proof +30, work matches the brief
      +15, milestones met (share of milestones x 25), on time +10
    client points:     no delivery proof +30, work does not match
      the brief +20, milestones not met (share missed x 25),
      late delivery +15
  suggested freelancer share = freelancer points /
      (freelancer points + client points), rounded to the nearest
  whole percent. If both sides score zero, the split is 50/50 and
  the assessment says so. The suggestion is a starting point for
  a human mediator, not a ruling.

Reputation score (explained in full in ``reputation_score``):
  score = completion (up to 60) + on-time delivery (up to 20)
          + average rating (up to 20) - dispute penalties
  Bands: EXCELLENT 80+, GOOD 60-79, FAIR 40-59, POOR below 40.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Money
# ---------------------------------------------------------------------------

# Demo platform fee: 5% of whatever is released. Shown on every
# release so both sides can see exactly what the platform takes.
FEE_RATE = 0.05

# Fixed DEMO exchange rate, for the rough USD guide only. Not live.
NGN_PER_USD = 1_500


def calculate_fee(amount_ngn: int) -> dict[str, int]:
    """Split an amount being released into fee and freelancer payout.

    ``amount_ngn`` is the amount coming out of escrow (a whole
    milestone, or the whole gig). The fee is 5% of it, rounded to
    the nearest whole naira; the freelancer receives the rest.
    The client has already paid the agreed amount in full — the
    fee never adds anything on top of it.

    Raises ValueError for a negative amount.
    """
    if amount_ngn < 0:
        raise ValueError(
            f"Amount cannot be negative, got {amount_ngn!r}."
        )
    fee = int(round(amount_ngn * FEE_RATE))
    return {
        "amount_ngn": amount_ngn,
        "fee_ngn": fee,
        "freelancer_receives_ngn": amount_ngn - fee,
        "fee_rate_percent": 5,
    }


def format_money(amount_ngn: int) -> str:
    """Format whole naira as e.g. "₦200,000 (≈ $133.33)".

    The USD figure is a rough guide at the fixed DEMO rate of
    ₦1,500 = $1, not a live exchange rate.
    """
    usd = amount_ngn / NGN_PER_USD
    return f"₦{amount_ngn:,} (≈ ${usd:,.2f})"


# ---------------------------------------------------------------------------
# Escrow lifecycle
# ---------------------------------------------------------------------------

GIG_STATES = (
    "CREATED",
    "FUNDED",
    "IN_PROGRESS",
    "DELIVERED",
    "RELEASED",
    "DISPUTED",
    "RESOLVED",
    "REFUNDED",
)

STATE_LABELS = {
    "CREATED": "Created — waiting for the client to fund escrow",
    "FUNDED": "Funded — money held in escrow",
    "IN_PROGRESS": "In progress — freelancer is working",
    "DELIVERED": "Delivered — waiting for the client to confirm",
    "RELEASED": "Released — freelancer paid in full",
    "DISPUTED": "Disputed — money frozen while the dispute is settled",
    "RESOLVED": "Resolved — money split as the resolution decided",
    "REFUNDED": "Refunded — money returned to the client",
}

# Which state each action may move a gig from, and where it lands.
# A gig in DISPUTED cannot be released or delivered — it must be
# resolved first. A gig that is RELEASED or REFUNDED is finished
# and cannot move again.
ALLOWED_TRANSITIONS = {
    "fund": (("CREATED",), "FUNDED"),
    "start": (("FUNDED",), "IN_PROGRESS"),
    "deliver": (("IN_PROGRESS",), "DELIVERED"),
    "release": (("DELIVERED",), "RELEASED"),
    "dispute": (
        ("FUNDED", "IN_PROGRESS", "DELIVERED"),
        "DISPUTED",
    ),
    "resolve": (("DISPUTED",), "RESOLVED"),
    "refund": (("DISPUTED",), "REFUNDED"),
}

MILESTONE_STATES = ("PENDING", "DELIVERED", "RELEASED", "REFUNDED")


@dataclass
class Milestone:
    """One slice of a gig, paid for when that slice is delivered."""

    title: str
    amount_ngn: int  # must sum, across milestones, to the gig amount
    status: str = "PENDING"  # PENDING / DELIVERED / RELEASED / REFUNDED


@dataclass
class Dispute:
    """A dispute raised on a gig, with its assessment and outcome."""

    raised_by: str  # "client" or "freelancer"
    reason: str
    assessment: dict | None = None  # from assess_dispute()
    resolution: str | None = None  # human-readable outcome


@dataclass
class Gig:
    """One gig moving through the escrow lifecycle (DEMO)."""

    gig_id: str  # e.g. "GP-001"
    title: str
    client: str  # fictional DEMO name, ends with "(DEMO)"
    freelancer: str  # fictional DEMO name, ends with "(DEMO)"
    amount_ngn: int  # total agreed amount, held in escrow once funded
    milestones: list[Milestone] = field(default_factory=list)
    state: str = "CREATED"
    dispute: Dispute | None = None
    released_ngn: int = 0  # total paid out to the freelancer so far
    fees_ngn: int = 0  # total platform fees taken so far
    refunded_ngn: int = 0  # total returned to the client so far
    history: list[str] = field(default_factory=list)

    @property
    def held_ngn(self) -> int:
        """Money still sitting in escrow for this gig."""
        return (
            self.amount_ngn
            - self.released_ngn
            - self.fees_ngn
            - self.refunded_ngn
        )

    @property
    def milestones_met(self) -> int:
        return sum(1 for m in self.milestones if m.status != "PENDING")

    def _record(self, event: str) -> None:
        self.history.append(event)


def _check_transition(gig: Gig, action: str) -> str:
    """Validate a lifecycle action; return the state it lands in.

    Raises ValueError if the gig's current state does not allow
    the action — for example releasing a gig that was never funded,
    or delivering a gig that is already disputed.
    """
    allowed_from, lands_in = ALLOWED_TRANSITIONS[action]
    if gig.state not in allowed_from:
        raise ValueError(
            f"Cannot {action} a gig in state {gig.state}: "
            f"{action} is only allowed from "
            + ", ".join(allowed_from)
            + f". {STATE_LABELS[gig.state]}."
        )
    return lands_in


def create_gig(gig_id: str, title: str, client: str, freelancer: str,
               amount_ngn: int,
               milestones: list[tuple[str, int]]) -> Gig:
    """Create a gig in state CREATED.

    ``milestones`` is a list of (title, amount) pairs whose amounts
    must add up exactly to ``amount_ngn`` — every naira of the gig
    belongs to a milestone, so nothing is ever released without a
    milestone behind it. Raises ValueError for a non-positive
    amount, empty milestones, or milestones that do not sum to the
    gig amount.
    """
    if amount_ngn <= 0:
        raise ValueError(
            f"Gig amount must be positive, got {amount_ngn!r}."
        )
    if not milestones:
        raise ValueError("A gig needs at least one milestone.")
    total = sum(amount for _title, amount in milestones)
    if total != amount_ngn:
        raise ValueError(
            f"Milestones add up to ₦{total:,}, not the gig amount "
            f"₦{amount_ngn:,}. Milestone amounts must sum exactly "
            "to the gig amount."
        )
    for title_m, amount in milestones:
        if amount <= 0:
            raise ValueError(
                f"Milestone {title_m!r} must be positive, "
                f"got {amount!r}."
            )
    gig = Gig(
        gig_id=gig_id,
        title=title,
        client=client,
        freelancer=freelancer,
        amount_ngn=amount_ngn,
        milestones=[
            Milestone(title=t, amount_ngn=a) for t, a in milestones
        ],
    )
    gig._record(
        f"Created: {title!r} for {format_money(amount_ngn)} "
        f"({len(milestones)} milestone(s))."
    )
    return gig


def fund_gig(gig: Gig) -> Gig:
    """Client pays the full amount into escrow: CREATED -> FUNDED.

    In this demo no money actually moves — funding is a state
    change that records that the client has paid in, so the
    freelancer can start work knowing the money is held.
    """
    gig.state = _check_transition(gig, "fund")
    gig._record(f"Funded: {format_money(gig.amount_ngn)} held in escrow.")
    return gig


def start_work(gig: Gig) -> Gig:
    """Freelancer starts work: FUNDED -> IN_PROGRESS."""
    gig.state = _check_transition(gig, "start")
    gig._record("Work started.")
    return gig


def deliver_milestone(gig: Gig, index: int) -> Gig:
    """Freelancer delivers one milestone.

    The milestone moves PENDING -> DELIVERED. The gig itself moves
    IN_PROGRESS -> DELIVERED only when every milestone has been
    delivered. Raises ValueError for a bad index, a milestone
    already delivered, or a gig that is not in progress.
    """
    if gig.state != "IN_PROGRESS":
        raise ValueError(
            f"Cannot deliver a milestone while the gig is "
            f"{gig.state}. The gig must be IN_PROGRESS."
        )
    if not 0 <= index < len(gig.milestones):
        raise ValueError(
            f"Milestone index {index} out of range: this gig has "
            f"{len(gig.milestones)} milestone(s)."
        )
    milestone = gig.milestones[index]
    if milestone.status != "PENDING":
        raise ValueError(
            f"Milestone {index + 1} ({milestone.title!r}) is already "
            f"{milestone.status}."
        )
    milestone.status = "DELIVERED"
    gig._record(
        f"Milestone {index + 1} delivered: {milestone.title!r} "
        f"({format_money(milestone.amount_ngn)})."
    )
    if all(m.status != "PENDING" for m in gig.milestones):
        gig.state = "DELIVERED"
        gig._record("All milestones delivered — waiting for the "
                    "client to confirm.")
    return gig


def release_milestone(gig: Gig, index: int) -> dict[str, int]:
    """Client confirms one delivered milestone; its money releases.

    The 5% demo fee is taken from the milestone amount and the
    rest goes to the freelancer. The milestone moves
    DELIVERED -> RELEASED. The gig moves to RELEASED once every
    milestone has been released. It can be called while the gig
    is IN_PROGRESS (some milestones delivered, others still being
    worked on) or DELIVERED (all milestones delivered).
    Returns the fee breakdown.
    Raises ValueError for a bad index, a milestone that has not
    been delivered, or a gig that is not IN_PROGRESS or DELIVERED.
    """
    if gig.state not in ("IN_PROGRESS", "DELIVERED"):
        raise ValueError(
            f"Cannot release a milestone while the gig is "
            f"{gig.state}. The gig must be IN_PROGRESS or "
            "DELIVERED — the milestone delivered and waiting "
            "for confirmation."
        )
    if not 0 <= index < len(gig.milestones):
        raise ValueError(
            f"Milestone index {index} out of range: this gig has "
            f"{len(gig.milestones)} milestone(s)."
        )
    milestone = gig.milestones[index]
    if milestone.status != "DELIVERED":
        raise ValueError(
            f"Milestone {index + 1} ({milestone.title!r}) is "
            f"{milestone.status}, not DELIVERED — it cannot be "
            "released yet."
        )
    split = calculate_fee(milestone.amount_ngn)
    milestone.status = "RELEASED"
    gig.released_ngn += split["freelancer_receives_ngn"]
    gig.fees_ngn += split["fee_ngn"]
    gig._record(
        f"Milestone {index + 1} released: freelancer receives "
        f"{format_money(split['freelancer_receives_ngn'])}, fee "
        f"{format_money(split['fee_ngn'])}."
    )
    if all(m.status == "RELEASED" for m in gig.milestones):
        gig.state = "RELEASED"
        gig._record("Gig fully released — freelancer paid in full.")
    return split


def release_gig(gig: Gig) -> dict[str, int]:
    """Client confirms delivery of the whole gig; all money releases.

    Every delivered milestone releases at once, each with its own
    5% fee shown in the breakdown. Equivalent to confirming each
    milestone one by one. Returns the total fee breakdown.
    """
    if gig.state != "DELIVERED":
        raise ValueError(
            f"Cannot release a gig in state {gig.state}. The gig "
            "must be DELIVERED — all work delivered and waiting "
            "for the client to confirm."
        )
    total_fee = 0
    total_paid = 0
    for index, milestone in enumerate(gig.milestones):
        if milestone.status == "DELIVERED":
            split = release_milestone(gig, index)
            total_fee += split["fee_ngn"]
            total_paid += split["freelancer_receives_ngn"]
    return {
        "amount_ngn": total_paid + total_fee,
        "fee_ngn": total_fee,
        "freelancer_receives_ngn": total_paid,
        "fee_rate_percent": 5,
    }


# ---------------------------------------------------------------------------
# Disputes
# ---------------------------------------------------------------------------

DISPUTE_REASONS = (
    "work not delivered",
    "work does not match the brief",
    "work delivered late",
    "client will not confirm delivery",
    "payment not released",
    "other",
)


def raise_dispute(gig: Gig, raised_by: str, reason: str) -> Gig:
    """Freeze a gig over a disagreement: FUNDED / IN_PROGRESS /
    DELIVERED -> DISPUTED.

    While DISPUTED, no milestone can be delivered or released —
    the money stays frozen in escrow until the dispute is
    resolved. ``raised_by`` is "client" or "freelancer".
    Raises ValueError for an invalid raiser or a gig state that
    cannot be disputed.
    """
    raiser = str(raised_by or "").strip().lower()
    if raiser not in ("client", "freelancer"):
        raise ValueError(
            f"Dispute must be raised by 'client' or 'freelancer', "
            f"got {raised_by!r}."
        )
    gig.state = _check_transition(gig, "dispute")
    gig.dispute = Dispute(raised_by=raiser, reason=reason)
    gig._record(f"Dispute raised by the {raiser}: {reason}. "
                "Escrow frozen.")
    return gig


def assess_dispute(gig: Gig, evidence: dict) -> dict:
    """Suggest a fair split of the escrowed money from the evidence.

    ``evidence`` is a dict of demo facts about the gig:
      delivery_proof (bool)   — freelancer submitted proof of
                                delivery (files, links, screenshots)
      work_matches_brief (bool) — the delivered work matches what
                                was agreed
      milestones_met (int)     — how many milestones were delivered
      days_late (int)          — how many days past the deadline
                                the delivery came (0 = on time)
      client_replied (bool)    — client replied to messages about
                                the work
      client_confirmed_part (bool) — client confirmed part of the
                                work in messages

    Scoring, explained so either side can see why:
      freelancer points: delivery proof +30, work matches brief
        +15, each milestone met is worth 25 / total milestones,
        on time +10.
      client points: no delivery proof +30, work does not match
        the brief +20, each milestone missed is worth 25 / total
        milestones, late delivery +15, client replied and raised
        the problem in messages +5 (a client who engaged in good
        faith is not ignored).
      client_confirmed_part adds +10 freelancer points — the
        client accepted some of the work, so some payment is due
        for it.

    Suggested freelancer share = freelancer points / total
    points, rounded to the nearest whole percent. Both sides at
    zero points means no evidence either way: 50/50, and the
    assessment says so. The split applies to the money still held
    in escrow. This is a suggestion for a human mediator, not a
    ruling — it cannot enforce anything.
    """
    total_milestones = max(len(gig.milestones), 1)
    met = int(evidence.get("milestones_met", 0))
    met = max(0, min(met, len(gig.milestones)))
    missed = len(gig.milestones) - met
    days_late = max(0, int(evidence.get("days_late", 0)))
    proof = bool(evidence.get("delivery_proof", False))
    matches = bool(evidence.get("work_matches_brief", False))
    replied = bool(evidence.get("client_replied", False))
    confirmed_part = bool(evidence.get("client_confirmed_part", False))

    freelancer_points = 0
    client_points = 0
    reasons: list[str] = []

    if proof:
        freelancer_points += 30
        reasons.append("Delivery proof submitted: +30 freelancer — "
                       "there is something concrete to judge the "
                       "work by.")
    else:
        client_points += 30
        reasons.append("No delivery proof: +30 client — the "
                       "freelancer has shown nothing delivered.")
    if matches:
        freelancer_points += 15
        reasons.append("Work matches the brief: +15 freelancer.")
    else:
        client_points += 20
        reasons.append("Work does not match the brief: +20 client — "
                       "the client did not get what was agreed.")
    met_points = round(25 * met / total_milestones)
    missed_points = round(25 * missed / total_milestones)
    freelancer_points += met_points
    client_points += missed_points
    reasons.append(
        f"Milestones met {met} of {len(gig.milestones)}: "
        f"+{met_points} freelancer, +{missed_points} client."
    )
    if days_late == 0:
        freelancer_points += 10
        reasons.append("Delivered on time: +10 freelancer.")
    else:
        client_points += 15
        reasons.append(f"Delivered {days_late} day(s) late: "
                       "+15 client.")
    if replied:
        client_points += 5
        reasons.append("Client replied to messages and raised the "
                       "problem: +5 client — the client engaged "
                       "rather than going silent.")
    if confirmed_part:
        freelancer_points += 10
        reasons.append("Client confirmed part of the work in "
                       "messages: +10 freelancer — accepted work "
                       "deserves payment.")

    total_points = freelancer_points + client_points
    if total_points == 0:
        freelancer_share = 50
        reasons.append("No evidence either way: 50/50 split "
                       "suggested, and a mediator should ask both "
                       "sides for proof.")
    else:
        freelancer_share = round(
            100 * freelancer_points / total_points
        )
    client_share = 100 - freelancer_share
    held = gig.held_ngn
    freelancer_amount = round(held * freelancer_share / 100)
    client_amount = held - freelancer_amount

    if freelancer_share >= 80:
        suggestion = (
            "Release most of the escrow to the freelancer — the "
            "evidence strongly favours the work having been done."
        )
    elif freelancer_share <= 20:
        suggestion = (
            "Refund most of the escrow to the client — the evidence "
            "strongly favours the work not having been done."
        )
    else:
        suggestion = (
            "Split the escrow — both sides have a real case, so "
            "each keeps the share the evidence supports."
        )

    assessment = {
        "freelancer_points": freelancer_points,
        "client_points": client_points,
        "freelancer_share_percent": freelancer_share,
        "client_share_percent": client_share,
        "held_ngn": held,
        "freelancer_amount_ngn": freelancer_amount,
        "client_amount_ngn": client_amount,
        "suggestion": suggestion,
        "reasons": reasons,
    }
    if gig.dispute is not None:
        gig.dispute.assessment = assessment
    return assessment


def resolve_dispute(gig: Gig, assessment: dict | None = None) -> dict:
    """Settle a disputed gig using the dispute assessment.

    The escrowed money is split as the assessment suggests: the
    freelancer's share is released (less the 5% demo fee on that
    share), and the client's share is refunded. The gig moves to
    RESOLVED if the freelancer keeps anything, or REFUNDED if the
    whole amount goes back to the client. Raises ValueError if the
    gig is not DISPUTED or no assessment exists.
    """
    if gig.state != "DISPUTED":
        raise ValueError(
            f"Cannot resolve a dispute on a gig in state "
            f"{gig.state}. The gig must be DISPUTED."
        )
    if assessment is None:
        assessment = (gig.dispute.assessment
                      if gig.dispute is not None else None)
    if assessment is None:
        raise ValueError(
            "Cannot resolve without an assessment — run "
            "assess_dispute first so the split is explained."
        )
    held = gig.held_ngn
    freelancer_share = assessment["freelancer_share_percent"]
    freelancer_gross = round(held * freelancer_share / 100)
    split = calculate_fee(freelancer_gross)
    gig.released_ngn += split["freelancer_receives_ngn"]
    gig.fees_ngn += split["fee_ngn"]
    gig.refunded_ngn += held - freelancer_gross
    for milestone in gig.milestones:
        if milestone.status == "DELIVERED":
            milestone.status = "RELEASED"
        elif milestone.status == "PENDING":
            milestone.status = "REFUNDED"
    if freelancer_gross == 0:
        gig.state = "REFUNDED"
        outcome = (
            f"Refunded in full: {format_money(held)} returned to "
            "the client."
        )
    elif freelancer_gross == held:
        gig.state = "RESOLVED"
        outcome = (
            f"Released in full: freelancer receives "
            f"{format_money(split['freelancer_receives_ngn'])} "
            f"after a {format_money(split['fee_ngn'])} fee."
        )
    else:
        gig.state = "RESOLVED"
        outcome = (
            f"Split {freelancer_share}% / "
            f"{100 - freelancer_share}%: freelancer receives "
            f"{format_money(split['freelancer_receives_ngn'])} "
            f"after a {format_money(split['fee_ngn'])} fee; client "
            f"is refunded "
            f"{format_money(held - freelancer_gross)}."
        )
    if gig.dispute is not None:
        gig.dispute.resolution = outcome
    gig._record(f"Dispute resolved. {outcome}")
    return {
        "freelancer_share_percent": freelancer_share,
        "freelancer_gross_ngn": freelancer_gross,
        "fee_ngn": split["fee_ngn"],
        "freelancer_receives_ngn": split["freelancer_receives_ngn"],
        "client_refund_ngn": held - freelancer_gross,
        "outcome": outcome,
        "new_state": gig.state,
    }


# ---------------------------------------------------------------------------
# Trust / reputation score
# ---------------------------------------------------------------------------

REPUTATION_BANDS = (
    (80, "EXCELLENT"),
    (60, "GOOD"),
    (40, "FAIR"),
    (0, "POOR"),
)


def reputation_band(score: int) -> str:
    """Band for a reputation score: EXCELLENT 80+, GOOD 60-79,
    FAIR 40-59, POOR below 40."""
    for threshold, band in REPUTATION_BANDS:
        if score >= threshold:
            return band
    return "POOR"


@dataclass
class UserHistory:
    """A fictional DEMO user's past gig history, for scoring."""

    name: str  # fictional DEMO name, ends with "(DEMO)"
    role: str  # "freelancer" or "client"
    gigs_completed: int = 0
    gigs_total: int = 0
    gigs_on_time: int = 0
    disputes_lost: int = 0
    disputes_raised: int = 0
    ratings: list[int] = field(default_factory=list)  # 1-5 each


def reputation_score(history: UserHistory) -> dict:
    """Score a fictional user 0-100 from their DEMO history.

    The score is built in the open, so anyone can check it:
      completion: up to 60 points — completed gigs / total gigs
        x 60. A user who finishes what they start scores here.
      on-time: up to 20 points — on-time gigs / completed gigs
        x 20. Late delivery costs points.
      ratings: up to 20 points — average rating / 5 x 20.
      disputes: -10 per dispute lost, -5 per dispute raised and
        not lost (raising disputes is not free, but it is not
        punished as hard as losing one).
    The total is clamped to 0-100. A user with no gigs at all
    scores 0 with the band POOR and an explanation saying there
    is no history to judge — a new user is unproven, not trusted.
    """
    if history.gigs_total <= 0:
        return {
            "name": history.name,
            "role": history.role,
            "score": 0,
            "band": "POOR",
            "completion_points": 0,
            "on_time_points": 0,
            "rating_points": 0,
            "dispute_penalty": 0,
            "average_rating": None,
            "explanation": (
                "No gig history yet — a new user is unproven, not "
                "trusted. Score 0 until they complete work."
            ),
        }
    completion_points = round(
        60 * history.gigs_completed / history.gigs_total
    )
    if history.gigs_completed > 0:
        on_time_points = round(
            20 * history.gigs_on_time / history.gigs_completed
        )
    else:
        on_time_points = 0
    if history.ratings:
        average = sum(history.ratings) / len(history.ratings)
        rating_points = round(20 * average / 5)
    else:
        average = None
        rating_points = 0
    penalty = 10 * history.disputes_lost + 5 * (
        history.disputes_raised - history.disputes_lost
    )
    score = max(
        0,
        min(
            100,
            completion_points + on_time_points + rating_points
            - penalty,
        ),
    )
    parts = [
        f"Completion {history.gigs_completed}/{history.gigs_total} "
        f"gigs: +{completion_points} of 60.",
        f"On time {history.gigs_on_time}/{history.gigs_completed} "
        f"completed gigs: +{on_time_points} of 20.",
    ]
    if average is None:
        parts.append("No ratings yet: +0 of 20.")
    else:
        parts.append(
            f"Average rating {average:.1f}/5 from "
            f"{len(history.ratings)} rating(s): "
            f"+{rating_points} of 20."
        )
    if penalty:
        parts.append(
            f"Disputes: {history.disputes_lost} lost, "
            f"{history.disputes_raised - history.disputes_lost} "
            f"raised and not lost: -{penalty}."
        )
    else:
        parts.append("No disputes: no penalty.")
    return {
        "name": history.name,
        "role": history.role,
        "score": score,
        "band": reputation_band(score),
        "completion_points": completion_points,
        "on_time_points": on_time_points,
        "rating_points": rating_points,
        "dispute_penalty": penalty,
        "average_rating": average,
        "explanation": " ".join(parts),
    }


# ---------------------------------------------------------------------------
# DEMO ledger (fictional data)
# ---------------------------------------------------------------------------
# *** DEMO DATA — fictional gigs and users for demonstration only. ***
# No real person, platform or company is named. The names were
# invented for this project, the amounts are made up, and no money
# has moved. The towns (Keffi, Abuja, Lagos) are real places used
# only to make the demo feel concrete.

DEMO_USERS: list[UserHistory] = [
    UserHistory(
        name="Adaeze O. (DEMO freelancer)",
        role="freelancer",
        gigs_completed=18,
        gigs_total=19,
        gigs_on_time=17,
        disputes_lost=0,
        disputes_raised=1,
        ratings=[5, 5, 4, 5, 5, 4, 5, 5],
    ),
    UserHistory(
        name="Tunde B. (DEMO freelancer)",
        role="freelancer",
        gigs_completed=7,
        gigs_total=10,
        gigs_on_time=5,
        disputes_lost=1,
        disputes_raised=3,
        ratings=[4, 3, 4, 2, 5],
    ),
    UserHistory(
        name="Chiamaka N. (DEMO freelancer)",
        role="freelancer",
        gigs_completed=3,
        gigs_total=3,
        gigs_on_time=3,
        disputes_lost=0,
        disputes_raised=0,
        ratings=[5, 5, 5],
    ),
    UserHistory(
        name="Ibrahim S. (DEMO freelancer)",
        role="freelancer",
        gigs_completed=0,
        gigs_total=0,
        gigs_on_time=0,
        disputes_lost=0,
        disputes_raised=0,
        ratings=[],
    ),
    UserHistory(
        name="Mrs. Funke A. (DEMO client)",
        role="client",
        gigs_completed=12,
        gigs_total=12,
        gigs_on_time=12,
        disputes_lost=0,
        disputes_raised=0,
        ratings=[5, 5, 5, 4, 5],
    ),
    UserHistory(
        name="Emeka D. (DEMO client)",
        role="client",
        gigs_completed=4,
        gigs_total=6,
        gigs_on_time=4,
        disputes_lost=1,
        disputes_raised=2,
        ratings=[3, 4, 2, 4],
    ),
]


def _demo_gig(gig_id: str, title: str, client: str, freelancer: str,
              amount_ngn: int, milestones: list[tuple[str, int]],
              actions: list[str]) -> Gig:
    """Build one DEMO gig and run it through the given actions."""
    gig = create_gig(gig_id, title, client, freelancer, amount_ngn,
                     milestones)
    for action in actions:
        if action == "fund":
            fund_gig(gig)
        elif action == "start":
            start_work(gig)
        elif action.startswith("deliver:"):
            deliver_milestone(gig, int(action.split(":")[1]))
        elif action.startswith("release:"):
            release_milestone(gig, int(action.split(":")[1]))
        elif action == "release_all":
            release_gig(gig)
        elif action.startswith("dispute:"):
            _raiser, _reason = action.split(":", 1)[1].split("|", 1)
            raise_dispute(gig, _raiser, _reason)
    return gig


def build_demo_ledger() -> list[Gig]:
    """Build the DEMO ledger: fictional gigs in every state."""
    ledger = [
        _demo_gig(
            "GP-001", "Design a logo and brand sheet",
            "Mrs. Funke A. (DEMO client)",
            "Adaeze O. (DEMO freelancer)", 150_000,
            [("Logo concepts", 75_000), ("Final brand sheet", 75_000)],
            [],
        ),
        _demo_gig(
            "GP-002", "Build a small business website",
            "Mrs. Funke A. (DEMO client)",
            "Adaeze O. (DEMO freelancer)", 400_000,
            [("Homepage and about page", 200_000),
             ("Contact form and launch", 200_000)],
            ["fund"],
        ),
        _demo_gig(
            "GP-003", "Write 10 product descriptions",
            "Emeka D. (DEMO client)",
            "Chiamaka N. (DEMO freelancer)", 80_000,
            [("First 5 descriptions", 40_000),
             ("Last 5 descriptions", 40_000)],
            ["fund", "start"],
        ),
        _demo_gig(
            "GP-004", "Edit a 5-minute promo video",
            "Mrs. Funke A. (DEMO client)",
            "Tunde B. (DEMO freelancer)", 120_000,
            [("Rough cut", 60_000), ("Final cut with captions", 60_000)],
            ["fund", "start", "deliver:0", "deliver:1"],
        ),
        _demo_gig(
            "GP-005", "Data entry — 500 shop records",
            "Emeka D. (DEMO client)",
            "Chiamaka N. (DEMO freelancer)", 60_000,
            [("First 250 records", 30_000),
             ("Last 250 records", 30_000)],
            ["fund", "start", "deliver:0", "release:0"],
        ),
        _demo_gig(
            "GP-006", "Manage Instagram for one month",
            "Mrs. Funke A. (DEMO client)",
            "Adaeze O. (DEMO freelancer)", 200_000,
            [("Weeks 1-2 posts", 100_000),
             ("Weeks 3-4 posts and report", 100_000)],
            ["fund", "start", "deliver:0", "deliver:1",
             "release_all"],
        ),
        _demo_gig(
            "GP-007", "Build a booking form for a salon",
            "Emeka D. (DEMO client)",
            "Tunde B. (DEMO freelancer)", 180_000,
            [("Form and database", 90_000),
             ("Testing and handover", 90_000)],
            ["fund", "start",
             "dispute:client|work does not match the brief"],
        ),
        _demo_gig(
            "GP-008", "Translate a 20-page manual to Hausa",
            "Mrs. Funke A. (DEMO client)",
            "Ibrahim S. (DEMO freelancer)", 100_000,
            [("First 10 pages", 50_000),
             ("Last 10 pages", 50_000)],
            ["fund", "start", "deliver:0", "deliver:1",
             "dispute:freelancer|client will not confirm delivery"],
        ),
    ]

    # GP-008's dispute has already been assessed and resolved in
    # the demo ledger, so the ledger shows a RESOLVED gig as well
    # as a live DISPUTED one (GP-007). This lives inside the
    # builder so a rebuilt ledger matches the shipped one.
    assessment = assess_dispute(
        ledger[7],
        {
            "delivery_proof": True,
            "work_matches_brief": True,
            "milestones_met": 2,
            "days_late": 0,
            "client_replied": True,
            "client_confirmed_part": True,
        },
    )
    resolve_dispute(ledger[7], assessment)
    return ledger


DEMO_LEDGER: list[Gig] = build_demo_ledger()


def ledger_summary(gigs: list[Gig]) -> dict:
    """Summarise a ledger: counts per state and money held.

    ``held_ngn`` is the money still sitting in escrow across all
    gigs in the ledger — in this demo, fictional money that was
    never real.
    """
    by_state: dict[str, int] = {state: 0 for state in GIG_STATES}
    for gig in gigs:
        by_state[gig.state] = by_state.get(gig.state, 0) + 1
    return {
        "total_gigs": len(gigs),
        "by_state": {k: v for k, v in by_state.items() if v},
        "total_value_ngn": sum(g.amount_ngn for g in gigs),
        "held_ngn": sum(g.held_ngn for g in gigs),
        "released_ngn": sum(g.released_ngn for g in gigs),
        "fees_ngn": sum(g.fees_ngn for g in gigs),
        "refunded_ngn": sum(g.refunded_ngn for g in gigs),
    }
