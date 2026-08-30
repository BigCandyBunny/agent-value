# Demo script — Shadow Maintenance Planner (sprint 001)

Audience: plant / maintenance / operations decision makers, Nordic process industry.
Duration: 10 minutes + questions. All data is synthetic (fictional P-100 pump series);
say so up front — it builds trust, not doubt.

## Measured numbers (quote these, they are ours)

- **0.39–0.49 NOK model cost per drafted work order** (Claude Sonnet, measured 2026-08-30, FX 10.4)
- **~19 seconds** from breach to complete draft, 4–5 model calls
- Every repair step carries a manual citation; a draft without one is rejected by code, not by hope

## Prep (before the meeting)

1. `.env` holds `ANTHROPIC_API_KEY`, `ANTHROPIC_WORKSPACE_ID`, and today's `AGENT_VALUE_USD_NOK`.
2. `make demo` — Postgres seeds itself; open http://localhost:5173.
3. Reset for a clean run if drafts exist from rehearsal:
   `docker exec agent-value-db psql -U agent -d agent_value -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"` then restart.
4. One rehearsal diagnosis, so you know the day's model output.

## The 10 minutes

**0:00 — Frame it (no slides).**
"This is a working agentic system, built by one person on a standard stack. Everything you'll
see — data, equipment manual, parts stock — is synthetic, so we can break things safely. The
question it answers: what does it look like when an AI agent joins your maintenance team
*without* being allowed to touch anything."

**1:00 — Fleet view.**
Three pumps. P-100 healthy, P-102 drifting warm, P-101 flagged red. Point at the grey pill if a
sensor were dead: "no data never renders as healthy here — that's a design rule, not a feature."

**2:00 — Open P-101. Tell the telemetry story.**
Vibration RMS climbing over three days, threshold line at 2.5 mm/s from the manual. "Your
technicians have seen this curve a hundred times. So has the agent — but it has to prove its
reading, as you're about to see."

**3:00 — Click "Run diagnosis". Talk over the ~20 seconds.**
"Right now the agent is querying telemetry windows, searching the equipment manual, checking
parts stock. It is not allowed to invent: its final draft is schema-checked in code, and a draft
that fails validation is rejected and logged — it never reaches this screen."

**3:30 — The draft. Slow down here, this is the demo.**
- Root cause: progressive drive-end bearing wear — with the numbers it used.
- First repair step: **lockout/tagout, §1.1** — safety first, cited.
- Every step carries `[man-p100 §x.y]` — click nothing, just point.
- Parts: SKF-6205 ×2 — "it checked stock before listing that."
- Confidence 0.72 — "it is calibrated to be honest, not impressive."

**5:00 — Open the provenance panel.**
The exact prompts, every tool call, every retrieved manual chunk. "When your quality system or
your auditor asks *why* — this is the answer. Nothing the agent did is invisible."
Point at the differential diagnosis in the tool traffic: it searched imbalance and misalignment
before concluding bearing wear.

**6:30 — The cost line.**
"This draft cost 0.39 kroner." Point at the session meter in the header. "The economics of
agentic AI in operations are not a cost question. They're a trust question — which is why the
next click matters more than this one."

**7:00 — The gate. Approve it.**
"The agent proposes; your engineer dispatches. No work order exists until a human clicks this.
Every decision writes an audit row. In a real deployment this gate is where autonomy is *earned*:
shadow first, recommend second, bounded autonomy only against a measured accuracy record."

**8:00 — What this means for your plant (the Trust Horizon).**
- Phase 1, shadow: the agent watches your real telemetry and drafts silently; your technicians
  score it. Zero physical risk, zero workflow change.
- Phase 2, recommend: drafts land in your CMMS as suggestions; humans dispatch.
- Phase 3, bounded autonomy: only for task classes with a proven record, inside hard limits.

**9:00 — Close on the offer.**
"What we'd actually do together starts smaller than this demo:
a **2-week Process Suitability Assessment** — fixed price. I map your maintenance and operations
workflows against risk and return, and you get a ranked list of where an agent is safe and
worth it, whether or not you ever hire me again.
If the list justifies it: a **6-week shadow-agent pilot** on one asset class, on your data,
ending with a measured accuracy score and a go/no-go you can defend to your board."

Stop talking. Let them ask.

## Objections you will get

- **"What about our data leaving the plant?"** Today's demo ran against a US endpoint with
  synthetic data. For a pilot: EU-region inference (Vertex/Bedrock EU or `inference_geo`), and
  the shadow phase can run on historian exports rather than live feeds.
- **"What if it hallucinates?"** Show, don't argue: the draft schema rejects any step without a
  manual citation, any confidence outside [0,1], any field the schema doesn't know — including
  an `approved` flag. Rejected output is logged and never rendered. Then point at the gate.
- **"Our union / works council?"** The system observes machines, not people. No individual
  performance metrics exist in the data model, and the technician's judgement is structurally
  required — the gate is not optional.
- **"What does it cost at scale?"** Multiply what they just saw: at 0.5 NOK per draft, a plant
  drafting 50 work orders a day spends under 10,000 NOK a year on the model. The pilot fee is
  the real number; say it plainly.

## After the meeting

Log their workflow examples in the sprint spec; they are input for sprints 002–005. If they
asked about procurement, transparency reporting, or knowledge capture — that's the next demo.
