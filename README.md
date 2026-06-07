# MDI Prep Team — Mentor ⇄ Mentee Matching Engine

Maps the incoming PGDM batch (mentees) to mentor groups, as fairly and as well as
possible across multiple factors. Built to replace last year's greedy script with a
**globally optimal**, **explainable** matcher.

---

## Why this is NOT a "deep learning model" (and why that's the right call)

The historical files contain **no record of who was mapped to whom last year**, and
no record of whether those matches were good. A supervised / deep-learning model needs
labelled examples to learn from — there are none here, so any neural classifier would
just be learning noise and dressing it up as science.

This problem is actually an **assignment / optimization** problem, not a prediction
problem: we *choose* the best allocation under hard constraints (everyone gets placed,
groups stay balanced). So the engine does three things:

1. **Pair mentors** into groups of 2 (an odd one becomes a group of 3), picking pairs
   that **complement each other** — different industries, different skills, a spread of
   work experience — so every trio of mentees gets broad coverage.
2. **Score** every (mentee, group) pair on an interpretable compatibility function.
3. **Assign** mentees to groups with a **global optimal solver** (`scipy`
   min-cost assignment) — best overall, not first-come-first-served.

**Where deep learning legitimately helps and *is* used:** the free-text fields (skills,
job roles, hobbies, specializations, certifications) are compared with **neural sentence
embeddings** (`sentence-transformers`, MiniLM). So "Financial Modeling" matches "Equity
Research" even with zero shared words — something last year's keyword/TF-IDF approach
could not do. If the embedding model isn't installed, it falls back to TF-IDF
automatically.

---

## Setup

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
```

(First run downloads the ~90 MB embedding model once, then caches it.)

## Usage

```bash
# 1) Validate the whole pipeline on last year's PG'25 data
./.venv/bin/python mentor_match.py --validate

# 2) Form THIS year's mentor groups now (mentee form still filling)
./.venv/bin/python mentor_match.py --groups-only --out output/pg26

# 3) Full run once the PG'26 mentee form is populated
./.venv/bin/python mentor_match.py \
    --mentors "~/Downloads/PG '26 _ Mentorship Interest Form _ PGDM (Responses).xlsx" \
    --mentees "~/Downloads/PGDM '26 Batch Details (Responses).xlsx" \
    --out output/pg26
```

Defaults point at the four files in `~/Downloads`, so usually you can just run
`--validate` or `--groups-only` with no paths.

## Outputs (in `output/`)

| File | Contents |
|---|---|
| `*_mentor_groups.csv` | every group, its two (or three) mentors, the group's field, avg work-ex, and combined industries |
| `*_assignments.csv` | every mentee → group, the match score, and a **plain-English "Why"** for each pairing |

## Tuning

Everything is in the `CONFIG` block at the top of `mentor_match.py`:

- `weights` — how much each factor counts when scoring a mentee↔group match.
  Current priority: **career field (0.42) > skills (0.22) > industry (0.16) >
  work-ex (0.12) > hobbies (0.08)**.
- `pairing_weights` — how mentors are paired for complementarity (skills diversity,
  industry diversity, work-ex spread).
- `workex_scale_months`, `sim_scale` — feature-shaping constants.

Change a number, re-run — no other edits needed.

## Handling the PG'25 → PG'26 column drift

A tolerant column resolver matches columns by keywords, so wording changes
("Organisation"/"Organization", "Specialisation"/"Specialization", trailing colons,
line breaks) don't break anything. The one real schema difference is handled
automatically:

- **PG'26 mentees state a `Preferred Specialization`; PG'25 mentees did not.**
  When the preference column is present, career-field match is the strongest signal.
  When it's absent (PG'25 validation), that weight is redistributed across the other
  factors and the run continues.

Duplicate form submissions (same email) are dropped automatically.

## A note for the prep team

Mentor field supply is **consulting-heavy** (about half of mentors pick
Consulting/Strategy). If mentee demand is more balanced across fields, some
consulting groups will receive mentees whose first choice was a different field — the
optimizer routes overflow to the next-best group. If you want tighter field matching,
recruit more mentors in the under-supplied fields (Finance, Operations, ProdMan).
