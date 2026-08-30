# Demo script — Procurement Negotiator (sprint 002)

Audience: procurement / supply-chain / CFO-track decision makers, Nordic SME and mid-market.
Duration: 10 minutes + questions. All suppliers are fictional; say so up front.

## Measured numbers (quote these, they are ours)

- **0.35–0.41 NOK model cost per sourcing draft** (Claude Sonnet, measured 2026-08-30, FX 10.4)
- **~25 seconds** from shortage to ranked proposal with a drafted email per vendor
- The cheapest bid on the board is **blocked live** by a deterministic gate, with the
  transparency-act reason printed next to it

## Prep

1. Same `.env` as demo 001; `make demo002`; open http://localhost:5173.
2. Reset if rehearsed: drop/recreate the schema (see demo 001 §prep), restart.
3. One rehearsal run — vendor ranking varies slightly run to run; the blocked bid does not.

## The 10 minutes

**0:00 — Frame it.**
"Same chassis as the maintenance demo, different department. The question here: can an AI agent
do a buyer's donkey work — sourcing, comparison, outreach drafting — without ever being able to
buy the wrong thing. Watch what the agent is *not allowed* to do."

**1:00 — Shortage board.**
"24 bearings, needed inside 14 days, stock is gone. Normally this is an afternoon of tabs,
emails and a spreadsheet." Click the shortage.

**1:30 — Click "Source suppliers". Talk over the ~25 seconds.**
"The agent reads the hard constraints for this commodity — max price, max lead time, required
certification, ESG verification — then searches a 50-vendor approved registry, drafts a
personalised RFQ email per candidate, and ranks them. It cannot send anything: every email is a
draft by construction, and its ranking is an opinion, not a decision."

**2:00 — The bid table. This is the demo.**
Four rows. Point at the bottom one first: **310 NOK — blocked.**
"That's the cheapest offer on the table, about half the winner's price. The agent was told to
include it. The gate refused it: the supplier's transparency due-diligence status is 'flagged'.
That verdict came from code reading the registry — not from the model, and not from a prompt.
No prompt injection, no clever wording, no bad model day can flip it, and the schema physically
rejects any agent output that even carries a verdict field."
Then the winner: "620 NOK, 8 days, certified, ESG-verified — selected by code as the first
*admissible* bid in the agent's ranking. The agent proposes value; the gate decides legality."

**4:00 — Negotiation threads.**
One thread per vendor: the drafted RFQ (marked *draft — not sent*), the agent's rationale, and
for the blocked bid, the gate's reasons inline. "Everything your auditor, or your own buyer,
would want to see — per vendor, in one place."

**5:30 — The gate has a second lock.**
"Approval re-checks the gate at decision time. If your constraints changed between the draft and
the signature — new price ceiling, a supplier's ESG status revoked — the approval is refused
even though the draft looked fine when it was written. The window for buying the wrong thing is
zero." (If asked to prove it: tighten the max price in the constraints table and click approve —
it 409s.)

**6:30 — Approve. Point at the audit trail idea and the cost meter.**
Shortage flips to resolved; every model call, draft and decision is a database row. "This
proposal cost 0.41 kroner of model time. The constraint is not the AI budget — it's how much
donkey work your buyers do that a gated agent could carry."

**7:30 — What this means for your purchasing function (the same Trust Horizon).**
Shadow: the agent watches real shortages and drafts silently; your buyers score it.
Recommend: proposals land for one commodity class; buyers dispatch.
Bounded autonomy: only for task classes with a proven record, inside the same hard gate.

**8:30 — The Åpenhetsloven angle (Norwegian prospects).**
"Your board signs a due-diligence statement every year. This gate is that statement, enforced at
the moment of purchase instead of audited after it. 'We cannot transact with a supplier we
couldn't defend' stops being a policy and becomes a property of the system."

**9:00 — Close on the offer.**
"A **procurement shadow pilot on one commodity class**, 4–6 weeks: your supplier data, your real
constraints in the gate, the agent drafting in shadow while your buyers keep deciding. You get a
measured hit rate — how often the agent's proposal matched or beat the buyer's choice — and a
gate your compliance team owns from day one."

Stop talking.

## Objections you will get

- **"Our supplier data is a mess."** The pilot starts with the registry build — that's deliberate
  value even if the agent never runs: most SMEs discover their vendor master is the actual
  bottleneck.
- **"The agent already avoided the bad supplier — why the gate?"** Show the spec-log lesson: it
  did, on a good day. The gate is for the other days, and it is what your auditor accepts —
  model behaviour is not a control; a database constraint is.
- **"Can it actually send the emails?"** Not in this build, on purpose. In a pilot, sending is
  phase 3, behind the same gate plus a human click. Drafting is 90% of the time saved.
- **"What about maverick buying outside the registry?"** The gate fails any supplier not in the
  registry — the agent literally cannot introduce an unvetted vendor. That's a control most
  manual processes don't have.

## After the meeting

Log their commodity classes and constraint examples in the sprint spec — real constraints make
the next conversation concrete. If transparency reporting came up, demo 004 is the follow-up.
