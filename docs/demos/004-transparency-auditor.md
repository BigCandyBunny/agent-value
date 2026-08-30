# Demo script — Transparency Auditor (sprint 004)

Audience: compliance leads, CFOs, sustainability/procurement officers of Norwegian companies
covered by Åpenhetsloven — anyone who owns the annual due-diligence statement and dreads June.
Duration: 10 minutes + questions. Portfolio is fictional; say so up front.

**Say this disclaimer early and verbatim — it is part of the pitch, not a hedge:**
"This is work-product support for your own compliance process, not legal advice. The tool drafts;
your compliance function reviews, decides and signs. That division of labour is enforced in the
software, and you'll see where."

## Measured numbers (quote these, they are ours)

- **0.42 NOK model cost per drafted statement**, ~21 seconds end to end (Claude Sonnet, measured
  2026-08-30, FX 10.4)
- 80-supplier synthetic portfolio, 5 planted red flags, **5/5 surfaced — recall is a test in the
  repo, not a claim on a slide**; zero clean suppliers flagged
- The validator rejected our own model live **twice in development** — both rejections are in the
  spec log with regression tests (see spec, "live" entries)

## Prep

1. Same `.env` as the other demos; `make demo004`; open http://localhost:5173.
2. One rehearsal run; eyeball the exposure map and click two source popovers (check layering).
3. **Do not run the test suite mid-demo** — it resets the demo database.

## The 10 minutes

**0:00 — Frame it.**
"Every larger Norwegian company writes an Åpenhetsloven due-diligence statement every year. The
painful part isn't the writing — it's proving where every sentence came from. This demo inverts
the usual AI risk: here, a sentence that cannot cite its source row *is not allowed to render*."

**0:45 — The disclaimer, verbatim (above).** Then: "Keep that in mind as you watch what the
human's role is."

**1:15 — Risk exposure, computed not opined.**
Scroll the exposure map. "Eighty suppliers. Five flagged. The agent didn't decide what's risky —
rules over the portfolio tables did: high-risk sector-geography combinations, missing social
certifications, stale audits over a spend threshold, adverse media, tier-2 exposure. Every signal
lists the rows that prove it. Recall on the planted flags is a pytest test."
Point at the tier-2 one: "The Norwegian tier-1 looks clean. Its cobalt sub-supplier in DR Congo
is the exposure — that link is a database row, and the rule found it."

**2:45 — Draft the statement.**
Click Draft statement. ~20 seconds, 42 øre. While it runs: "The model gets the risk signals with
their evidence refs and drafts three sections — organisation, findings, measures. Every claim
must carry source refs. A validator resolves each ref against the database; one unresolvable ref
rejects the whole statement, and it never reaches this screen."

**3:30 — Walk the statement.**
- Click a source popover on a findings claim: frozen evidence text, plus a **live** re-check
  against the database. "Click any claim, get the row. That's the audit conversation with
  Forbrukertilsynet you actually want to have."
- The aggregate claims in the organisation section: "even '80 suppliers across 13 countries'
  cites a source — the computed portfolio summary. More on why that matters in a minute."

**5:00 — Sign off, section by section.**
Approve the organisation section. The DRAFT watermark drops on that section only; the other two
keep it. "Nothing is published wholesale. Each section is approved by a named human, the decision
is recorded, and a decided section can't be silently re-decided — the database refuses. Re-draft
later and the old decisions stay in the audit trail."

**6:15 — The two war stories (this is the trust proof).**
"Building this, the validator caught our own model twice, live. First: it cited *real but
irrelevant* rows — the portfolio totals carried citations to individual suppliers that didn't
support them. A ref that resolves is not yet a ref that's relevant; we gave portfolio-level facts
their own citable source, and honestly: full claim-support checking is the next maturity step,
and we'll tell you that to your face. Second: the model once submitted the whole statement as one
JSON string — malformed, rejected, retried with feedback, all logged with its cost. Both are
regression tests now. That's what enforcement looks like instead of promising."

**8:00 — What this means for your June.**
"Your real registers — supplier master data, certification records, audit logs — replace our
synthetic tables. The rules become your risk methodology, visible and yours. The statement your
board signs cites your rows. And the marginal cost of a full re-draft after the data changes is
under one krone."

**9:00 — Close on the offer.**
"An **Åpenhetsloven readiness review: fixed price, two weeks.** We map your supplier data sources
against what the statement needs, encode a first version of your risk rules, and run this
pipeline on an anonymised extract of your real portfolio. You get the gap list, the working
exposure map, and a fixed-price proposal for the full build — or you stop there and keep all
three. Your legal counsel stays the author of your compliance position; we industrialise the
evidence underneath it."

Stop talking.

## Objections you will get

- **"Is this legal advice?"** No — and that's load-bearing, not small print. The tool drafts
  work-product; your compliance function and counsel decide and sign. The software enforces the
  human sign-off; it cannot publish anything.
- **"Our risk model is more nuanced than five rules."** Good — the rules are deliberately
  readable so your team can own them. The point is the architecture: risk computed from your
  data, prose chained to evidence. The readiness review starts from your methodology.
- **"The LLM could still write something misleading with a valid citation."** Correct, and we
  showed you exactly that failure live rather than hiding it. Resolvability is enforced today;
  claim-support checking is a known next step; and the human section sign-off is the backstop —
  which is why it's per section, not one button.
- **"We already do this in Excel."** So does everyone — once a year, painfully, with no audit
  trail from sentence to cell. Ask whoever wrote last year's statement how long the evidence
  hunt took, then compare it to clicking a claim.

## After the meeting

Their supplier-data landscape (which systems hold master data, certs, audits) goes in the sprint
spec — it is the requirements list for the readiness review. If tier-2 mapping drew interest,
the procurement demo (002) is the natural second meeting.
