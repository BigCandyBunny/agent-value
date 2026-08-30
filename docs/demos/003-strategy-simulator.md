# Demo script — Strategy Simulator (sprint 003)

Audience: CFO / strategy / plant-economics decision makers; also the most technical demo of the
five — it lands hardest with people who distrust "AI does the math".
Duration: 10 minutes + questions. Company model is fictional; say so up front.

## Measured numbers (quote these, they are ours)

- **0.08 NOK model cost per simulation**, ~6 seconds end to end (Claude Sonnet, measured
  2026-08-30, FX 10.4); a clarifying question costs 0.04 NOK
- **5,000 Monte Carlo paths, seeded**: two live runs returned bit-identical statistics
- The validator rejected our own model's prose **three times in development** before the numbers
  were clean — that story is the pitch (see spec log, "live" entries)

## Prep

1. Same `.env` as the other demos; `make demo003`; open http://localhost:5173.
2. One rehearsal run; eyeball the two charts (interval comparison and tornado).
3. Have the spec log's live entries open in a second tab if the audience is technical.

## The 10 minutes

**0:00 — Frame it.**
"Everyone has seen an LLM confidently invent a number. This demo is built on the opposite
contract: the model is not allowed to do arithmetic at all. It does two jobs — translate your
question into simulation parameters, and narrate results — and there is a validator between its
prose and your screen that rejects any number the engine didn't produce."

**1:00 — The company.**
Two fictional plants in the header: Skien 60% hedged, Fredrikstad 20% hedged. "One sentence of
setup: same shock, very different exposure. Keep that in mind."

**1:30 — Type the vague question first.**
`What happens if energy gets expensive?` → the agent replies with a question: which magnitude,
which horizon, which plant. "It is not allowed to guess a scenario for you. That cost four øre."

**2:30 — The real query.**
`Simulate a 40% Nord Pool spot price increase hitting both plants for one quarter.`
Six seconds. Then walk the result top to bottom:
- **Narration**: "every number in this paragraph was cross-checked against the engine — a figure
  that isn't in the engine's output rejects the whole text, and the model gets one retry."
- **Interval chart**: baseline band vs shocked band. "Mean falls from 3.6 MNOK to 0.7. The
  shocked band now crosses zero — a 25% chance this quarter goes negative."
- **Tornado**: "energy dominates by construction here — the point is the *shape* of the tool:
  swap in your variables and it ranks what actually moves your margin."
- **Per plant**: "Fredrikstad loses 1.7 MNOK, Skien 1.2 — the hedging difference you saw in the
  header, now in kroner. This is how a hedging decision becomes a board-ready number."

**5:00 — Reproducibility, the quiet killer feature.**
Run the same query again. Same statistics, to the last digit. "Seeded Monte Carlo: your CFO can
re-run the board deck's scenario in Q3 and get the Q1 numbers. Try that with a spreadsheet that
ten people have touched — or with a chatbot."

**6:00 — Tell the validator war story (technical audiences love this).**
"While building this, the validator rejected our own model three times. Once it derived an
average we hadn't computed — caught. Once it quoted the right number and our parser misread the
thousands separator — our bug, caught by the same gate. Once it said '95th percentile' and the
validator didn't know that was structure, not data. Every rejection is in the spec log with a
regression test. That is what 'the model never does the math' looks like when you enforce it
instead of promising it."

**7:30 — Download the summary.**
One click, a Markdown file: query, narration, the table, paths and seed. "The audit trail for a
strategy decision is one file."

**8:30 — What this means for your finance function.**
"This is not a forecasting product. It's a pattern: your cost model, deterministic and yours;
the model as a translator from executive language to parameters; and a hard wall between its
prose and your numbers. Anything your controllers can express as a model — energy, FX, demand,
tariffs — fits."

**9:00 — Close on the offer.**
"A **half-day strategy stress-test workshop**: bring three scenarios your board actually argues
about and one controller who owns your cost model. We encode a first version of the model
together, run your scenarios live, and you leave with the distributions, the tornado, and a
fixed-price proposal for building it on your real data — or nothing further, and you keep the
afternoon's results."

Stop talking.

## Objections you will get

- **"Our cost model is more complicated than two plants."** Of course — this one is deliberately
  small enough to audit in a demo. The pattern scales with the model your controllers already
  maintain; the workshop starts from their spreadsheet, not from ours.
- **"Why not just ask the LLM directly?"** Ask it the same question twice — you'll get two
  different numbers and no seed. Here the model never produces a number, so it cannot
  hallucinate one; twice the same query is twice the same answer.
- **"Monte Carlo isn't new."** Correct — the new part is the interface. Your board asks
  questions in Norwegian, not in simulation parameters, and the translation layer is now cheap,
  auditable, and refuses to guess.
- **"What are the distributions based on?"** Volatilities are inputs in the model, visible and
  yours to set — nothing is learned or hidden. The demo's are synthetic; the workshop uses your
  history.

## After the meeting

Their three board scenarios go in the sprint spec — they are the requirements list for a paid
build. If procurement or maintenance came up, those demos are ready.
