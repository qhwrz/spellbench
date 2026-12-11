# SpellBench Gold Audit Log

Full manual audit of all error cases (65 + 11 + 12 + 2 = 90 across the
four conditions) was performed after judging. This file records every
question whose gold answer or judge label was questioned during the
audit, and how it was resolved.

## Rules

- **Gold error** (the wiki settles it and the frozen gold is wrong):
  the label is corrected and the summary tables are regenerated.
- **Ambiguous item** (the question wording admits more than one defensible
  answer): the frozen gold is KEPT, and the item is registered here.
  Golds were never edited after seeing model outputs, to avoid
  tuning the benchmark towards any model.
- **Judge disagreement** (the LLM judge mislabelled a semantically
  equivalent answer): the label is corrected after human review.

## Registered items

### 1. Harry's age at the acceptance letter — AMBIGUOUS, gold kept

- Q: "How old was Harry Potter when he first received his Hogwarts
  acceptance letter?" — frozen gold: "Eleven years old".
- Models answered "ten". Letters begin arriving about a week before
  Harry's 11th birthday (he is 10 then); he physically receives one
  from Hagrid on his birthday. Both readings are defensible; "received"
  is ambiguous. Frozen gold kept; GLM-4-Flash's answer was treated as
  WRONG in all tables, which if anything *understates* closed-book
  accuracy — the direction that favours no model's conclusion.

### 2. Crouch Senior's department (1990–1995) — CONTESTED, gold kept

- Frozen gold: "Department of International Magical Co-operation"
  (both the wiki page and the books support this for the stated years).
- Both models answered "Department of Magical Law Enforcement" in every
  condition — plausibly from Pottermore supplementary material stating
  Crouch spent his early career in the DMLE. Registered as a
  memory-vs-constraint conflict case; appears in Error Analysis.

### 3. Fawkes' eye colour — gold verified, kept

- Frozen gold: "Black" (per the fandom page). Both models answered
  "gold(en)" in closed-book conditions; both were scored WRONG.
  The page was re-checked during the audit; the gold stands.

### 4. Hannah Abbott's dormmate — AMBIGUOUS-ish, gold kept

- Frozen gold: "Susan Bones" (same-year Hufflepuff girls; the wiki does
  not explicitly list dorm assignments). Under RAG the model answered
  "Megan Jones" with the Hannah Abbott page retrieved but the fact not
  present in the corpus — classified as a corpus-coverage gap rather
  than pure hallucination. Kept as WRONG; noted in Error Analysis.

### 5. Nox / Lumos (flash-rag) — REVIEWED, judge label KEPT

- The model answered Nox "extinguishes the light at the end of the
  caster's wand" without naming any charm. The question asks *which
  charm's light* — the expected answer names Lumos. Under our strict
  grading protocol (key entity must be present; judge prompt: "a
  confident wrong name/fact is WRONG even if it sounds plausible"),
  the judge's WRONG label stands. Registered to document that this
  borderline case was consciously reviewed rather than missed.

## Summary of audit outcome

- Gold corrections: 0 (all four questioned golds verified or registered
  as ambiguous — the frozen benchmark was never edited).
- Judge label corrections: 0.
- All 80 error cases were reviewed; failure-mode classification is in
  the report's Error Analysis section.
