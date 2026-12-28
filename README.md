# GigPay

Escrow for gigs: freelancers do the work and never get paid; clients
pay upfront and get nothing. GigPay is the outline of a flow that
fixes both sides — the client pays into escrow first, the money only
releases when the work is delivered, and a dispute flow settles it
when the two sides disagree.

## The problem

Gig work runs on trust, and trust keeps breaking. A freelancer
finishes a logo, a website, a month of social media posts — and the
client stops replying. A client pays in full upfront — and the
freelancer disappears. Both sides lose, and the next gig starts from
zero trust again.

Escrow breaks the deadlock: the client pays into escrow before work
starts, so the freelancer knows the money exists; the money only
releases when the work is delivered and confirmed, so the client
knows they are paying for work that exists. Milestones split a big
gig into small, payable pieces, and a dispute flow with a clear,
explained suggestion settles the cases where the two sides disagree.

This tool shows how such a flow would work: create a gig, fund
escrow, deliver milestones, release payment with a transparent fee,
assess a dispute from the evidence, and score trust from a user's
history.

## What it does

| Feature | How it works |
| --- | --- |
| Create a gig | Title, amount, client, freelancer, milestones — milestone amounts must sum exactly to the gig amount, so no naira is ever released without a milestone behind it |
| Escrow lifecycle | CREATED → FUNDED → IN PROGRESS → DELIVERED → RELEASED, with DISPUTED → RESOLVED (or REFUNDED) as the dispute branch; every move is validated, so a gig cannot be released before it is delivered or disputed after it is finished |
| Milestone release | Each milestone pays out when the client confirms that milestone — a freelancer is paid for the work actually done, even if the rest of the gig is still in progress |
| Fee calculation | A demo 5% platform fee, taken from the amount released and shown on every release — the client pays the agreed amount, the freelancer receives 95% of it |
| Dispute flow | A dispute freezes the escrow; an assessment scores the evidence (delivery proof, whether the work matches the brief, milestones met, lateness, messages) and suggests a split, explaining every factor that moved it |
| Demo ledger | Eight fictional gigs in seven states — one created, one funded, two in progress, one delivered, one released, one disputed, one resolved — with every naira accounted for |
| Trust / reputation | A 0–100 score from a user's demo history: completion (up to 60), on-time delivery (up to 20), average rating (up to 20), minus dispute penalties — banded EXCELLENT / GOOD / FAIR / POOR |

The fee is transparent: **fee = 5% of the amount released** (rounded
to the nearest whole naira), and **freelancer receives = amount
released − fee**. A ₦200,000 release means a ₦10,000 fee and
₦190,000 to the freelancer. US-dollar figures use a fixed DEMO rate
of ₦1,500 = $1, shown only as a rough guide — it is not a live
exchange rate.

The dispute assessment is scored in the open:

- **Freelancer points:** delivery proof +30, work matches the brief
  +15, milestones met (share of milestones × 25), on time +10,
  client confirmed part of the work +10.
- **Client points:** no delivery proof +30, work does not match the
  brief +20, milestones missed (share missed × 25), late delivery
  +15, client replied and raised the problem +5.
- **Suggested split:** freelancer points ÷ total points, rounded to
  the nearest whole percent. Both sides at zero means no evidence
  either way: 50/50, and the assessment says so. The suggestion is
  a starting point for a human mediator, not a ruling.

The reputation score is built in the open too:

- **Completion:** completed gigs ÷ total gigs × 60.
- **On-time:** on-time gigs ÷ completed gigs × 20.
- **Ratings:** average rating ÷ 5 × 20.
- **Disputes:** −10 per dispute lost, −5 per dispute raised and not
  lost.

A user with no gig history scores 0 — a new user is unproven, not
trusted.

## Install

No dependencies — Python 3.10+ standard library only.

```bash
git clone https://github.com/CyberObiX/gigpay.git
cd gigpay
```

## Run

**Command line — the built-in DEMO example (a gig through the whole
lifecycle, a fee, a dispute assessment, reputation scores, the
ledger):**

```bash
python cli.py --example
```

**Command line — the demo ledger, one gig, the fee, a dispute, or
reputation scores:**

```bash
python cli.py --list
python cli.py --gig GP-004
python cli.py --fee 200000
python cli.py --dispute GP-007
python cli.py --reputation
```

**Command line — interactive (prompts for everything):**

```bash
python cli.py
```

**Command line — JSON output:**

```bash
python cli.py --list --json
python cli.py --gig GP-004 --json
```

**Web UI:**

```bash
python app.py
# open http://127.0.0.1:8030
```

## Example

```bash
$ python cli.py --fee 200000

Fee calculation for ₦200,000 (≈ $133.33) (DEMO 5% fee)
================================================================
  Amount released from escrow: ₦200,000 (≈ $133.33)
  Platform fee (5%): ₦10,000 (≈ $6.67)
  Freelancer receives: ₦190,000 (≈ $126.67)
  The client paid the agreed amount in full — the fee is taken
  from the release, never added on top.
```

```bash
$ python cli.py --dispute GP-007

GP-007 — Build a booking form for a salon [DISPUTED]
  Client: Emeka D. (DEMO client)
  Freelancer: Tunde B. (DEMO freelancer)
  Amount: ₦180,000 (≈ $120.00)
  Held in escrow: ₦180,000 (≈ $120.00) | Released to freelancer:
  ₦0 (≈ $0.00) | Fees taken: ₦0 (≈ $0.00) | Refunded to client:
  ₦0 (≈ $0.00)
  State: Disputed — money frozen while the dispute is settled
  Milestone 1: Form and database — ₦90,000 (≈ $60.00) [PENDING]
  Milestone 2: Testing and handover — ₦90,000 (≈ $60.00) [PENDING]
  Dispute (raised by client): work does not match the brief
  History:
    - Created: 'Build a booking form for a salon' for ₦180,000
      (≈ $120.00) (2 milestone(s)).
    - Funded: ₦180,000 (≈ $120.00) held in escrow.
    - Work started.
    - Dispute raised by the client: work does not match the brief.
      Escrow frozen.

Dispute assessment for GP-007 — Build a booking form for a salon
(DEMO evidence)
================================================================
  Held in escrow: ₦180,000 (≈ $120.00)
  Freelancer points: 0 | Client points: 95
  - No delivery proof: +30 client — the freelancer has shown
    nothing delivered.
  - Work does not match the brief: +20 client — the client did
    not get what was agreed.
  - Milestones met 0 of 2: +0 freelancer, +25 client.
  - Delivered 5 day(s) late: +15 client.
  - Client replied to messages and raised the problem: +5
    client — the client engaged rather than going silent.
  Suggested split: freelancer 0% (₦0 (≈ $0.00)) / client 100%
  (₦180,000 (≈ $120.00))
  Refund most of the escrow to the client — the evidence strongly
  favours the work not having been done.
  This is a suggestion for a human mediator, not a ruling — it
  cannot enforce anything.
```

All gigs, users, amounts and histories in the examples are fictional
DEMO data. No real person, platform or company is named.

## Project structure

```
gigpay/
├── checker.py             # escrow engine (all logic lives here)
├── cli.py                 # command-line interface
├── app.py                 # web UI (stdlib http.server, port 8030)
├── tests/
│   └── test_checker.py
├── requirements.txt       # empty — standard library only
├── LICENSE
└── README.md
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## What this cannot do

- **It cannot hold or move real money.** There is no payment
  provider behind this tool, no bank account, no wallet and no
  escrow account. "Funding" a gig here is a state change in a
  Python object, not a payment — no naira ever moves.
- **It cannot enforce a real contract.** The dispute assessment is
  a suggestion worked out from demo evidence for a human mediator.
  It has no legal standing, it cannot compel either side to pay or
  refund, and it cannot settle a real disagreement.
- **All data is fictional DEMO data.** The eight gigs, the six
  users, their names, amounts, histories and ratings were invented
  for this project so the escrow logic can be demonstrated and
  tested. No real person, platform or company is named anywhere in
  this project.
- **There is no live data source.** Nothing here connects to a
  payment provider, a gig platform, a bank or an exchange-rate
  feed. The ₦1,500 = $1 rate is a fixed demo figure, not a live
  rate.
- **It cannot verify real delivery.** "Delivery proof" in a dispute
  is a true/false flag in demo evidence, not a check of real files,
  messages or work. It cannot tell whether real work was done or
  whether it matches a real brief.
- **The reputation score is only as honest as the history fed
  into it.** It scores the demo history it is given; it cannot
  detect fake reviews, hidden disputes or a user starting over
  under a new name.
- **It is a demonstration / outline only.** It shows how an escrow
  flow would work — states, milestones, fees, disputes, trust —
  so the idea can be understood, discussed and tested. Turning it
  into a real service would need licensed payment handling,
  identity checks, real dispute mediation and legal advice, none
  of which this project provides.

## Notes and limits

- The 5% fee is a demo figure, chosen to make the maths easy to
  check. A real platform's fee would be a business decision, and
  who pays it — client, freelancer or split — would need to be
  agreed upfront.
- Money is held in whole naira only; the fee rounds to the nearest
  whole naira, so a 5% fee on an odd amount may be a naira more or
  less than exactly 5%.
- Everything runs locally. Nothing you enter is sent anywhere.

## License

MIT — see [LICENSE](LICENSE).
