# Demo script — Knowledge Capture (sprint 005)

Audience: plant managers, operations directors, HR/competence leads in Nordic industry facing the
retirement wave — anyone who has watched thirty years of tacit knowledge walk out the gate.
Duration: 10 minutes + questions. The operator and transcripts are fictional; say so up front.

## Measured numbers (quote these, they are ours)

- **~0.20 NOK to structure one interview transcript**, ~14 seconds (Claude Sonnet, measured
  2026-08-30, FX 10.4); **~0.10 NOK per answered question**, ~6 seconds
- A full live session — three interviews ingested, three questions answered — cost **0.87 NOK**
- Every planted knowledge item is retrievable by a natural-language question — **recall is a
  pytest test**, not a claim
- Zero validator rejections in the live run: the guards built from the four earlier demos held

## Prep

1. Same `.env` as the other demos; `make demo005`; open http://localhost:5173.
2. **If the test suite has run since the last demo, reset the database first** (tests share the
   demo DB and leave residue): `docker compose down -v && docker compose up -d --wait`.
3. Rehearse once: ingest all three transcripts, approve them, ask one planted and one
   out-of-corpus question so the browser and the agenda are populated the way you want.

## The 10 minutes

**0:00 — Frame it with their pain.**
"Odd retires in November. Thirty-four years on these pumps. The manuals say nothing about which
valve sticks below minus fifteen or why P-102 always trips after a washdown — Odd does. This
demo is what it looks like to capture that before it leaves, and to hand it to the next crew in
a form they can question."

**0:45 — The works-council answer, before anyone asks (this wins Nordic rooms):**
"One thing first, because it decides whether this is deployable in a Nordic plant at all: this
system captures knowledge **about assets, not data about people**. The unit of storage is 'what
the fleet needs' — there are no performance metrics on any individual, no comparison between
operators, nothing that measures who asked what. The interviews are voluntary, scheduled,
recorded openly, and the operator sees exactly what was kept. Bring your works council into the
pilot design meeting — we insist on it, we don't route around it."

**1:45 — Ingest an interview.**
Click Ingest on 'Pumps and winter operation'. ~14 seconds, 20 øre. "The agent structures the
transcript into knowledge entries — each linked to an asset, each citing the exact passages it
came from. It can only cite passages from this transcript; the validator refuses anything else."
Point at the pending state: "And it is a draft. You — not the model — approve what becomes
plant knowledge." Approve it; the browser fills.

**3:15 — Ask a real question.**
`The discharge valve on P-100 will not open in the cold, what do I do?`
Six seconds. Read the answer aloud — nylon mallet, never the steel wrench. Click the source
chip: "That popover is the transcript passage, verbatim, re-checked live against the database.
The junior tech doesn't get 'the AI says so' — they get 'Odd said so, interview one, passage
three'."

**4:45 — The moment that builds trust: ask what nobody taught it.**
`How do I recalibrate the flow transmitter on the P-100 discharge line?`
"Watch what it does NOT do." → *Not captured.* "No invented procedure, no confident guess — in
a plant, a hallucinated maintenance step is a safety incident. The rule is structural: an answer
may only cite passages its own search returned. Nothing found, nothing said."

**5:45 — And the refusal is not a dead end.**
Scroll to the gap report. "That question is now line one of the agenda for the next interview
with Odd — grouped by asset, dated. The system turns every unanswerable question into the plan
for capturing what is missing. The gap report is the product as much as the answers are."

**7:00 — The compounding loop.**
"Interview → structure → approve → the crew asks → gaps drive the next interview. Every cycle,
the corpus covers more of what your crew actually asks — not what a documentation project
guessed they would ask. And it runs on the same chassis you have seen in the other demos: same
approval gate, same audit trail, same cost meter. Fifth application, one platform."

**8:00 — Cost, because someone is computing it.**
"Structuring an interview: twenty øre. An answer: ten. If Odd gives you ten interviews before
November, the model cost of capturing his career is about two kroner. The scarce resource is
Odd's remaining Tuesdays — which is exactly why the gap report exists: it makes every interview
hour count."

**9:00 — Close on the offer.**
"A **knowledge-capture pilot for one crew**: we design the interview program with you and your
works council, run the first three interview sessions with one retiring operator, deploy this
assistant on the captured corpus for that crew, and hand over the gap-driven agenda for the
remaining sessions. Fixed scope, one crew, one operator — you see recall, refusal, and the
works-council process on your own plant before deciding anything bigger."

Stop talking.

## Objections you will get

- **"GDPR? The union will block this."** That's why the design starts there: knowledge about
  assets, no individual metrics, voluntary open interviews, operator review of what's kept, and
  the works council in the pilot design meeting by default. Most 'AI at work' projects fail this
  test because surveillance is bolted on somewhere; here there is nothing to surveil with.
- **"Why not just write better documentation?"** Thirty years of documentation projects say the
  knowledge doesn't come out that way. It comes out as answers to real questions — so the system
  is built around questions: asked ones get cited answers, unanswerable ones get interview time.
- **"What if the model makes something up?"** It structurally can't render it: every sentence
  shown must cite a transcript passage its own search returned, or the whole answer is rejected.
  You saw the refusal live. The failure mode is 'not captured yet' — never a wrong procedure.
- **"Our knowledge is in Polish/Norwegian/dialect."** The corpus is whatever the operator says,
  in their language; the demo corpus is English for the room. The pilot uses your language —
  that's part of what the first three sessions validate.

## After the meeting

The names of their next three retirements and the assets those operators own go in the sprint
spec — that is the pilot's scoping list. If asset health came up, demo 001 runs on the same
fleet this corpus talks about; show the two together in the follow-up.
