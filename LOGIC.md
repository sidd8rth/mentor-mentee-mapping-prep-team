# How the Mentor–Mentee Matching Works
### A plain-English explainer (no tech background needed)

This document explains, in simple terms, how we decide which mentors go together
and which mentees get assigned to them. No code, no jargon. If someone asks
"how did the computer decide this?", this is the answer.

---

## 1. The goal

Every year we have:
- **Mentors** — seniors who volunteered to guide juniors (they fill the *Interest Form*).
- **Mentees** — the incoming batch (they fill the *Batch Details* form).

We need to:
1. Put mentors into **small teams of 2** (sometimes 3).
2. Give each team a handful of **mentees** (about 4–5 each).
3. Do this so that, *as much as possible*, each mentee gets mentors who fit their
   interests and background.

Think of it like seating people at dinner tables so everyone has the best possible
conversation — except we do it with maths so it's fair and consistent for hundreds
of people at once.

---

## 2. First we pair up the mentors (teams of 2)

We don't pair mentors randomly. Two rules:

**Rule A — Same field.** Both mentors in a team mentor the *same area*
(e.g. both Consulting, or both Finance). That way the team has a clear identity, and
a mentee who wants Finance lands with two Finance people.

**Rule B — But different from each other.** Within that field, we deliberately pick
two people who are **not clones**. We look for:
- **Different industries** (e.g. one from Banking, one from IT)
- **Different skills** (one strong in Excel modelling, the other in strategy)
- **A spread of experience** (e.g. one with 2 years, one with 4 years)

**Why?** A mentee with two identical mentors learns one perspective twice. A mentee
with two *complementary* mentors gets twice the range — more industries, more skills,
more advice. That's a better experience.

> **Example:** Group G002 puts a mentor with 4+ years in *Manufacturing* together with
> a mentor with 2 years in *Banking* — both Consulting-focused, but very different
> backgrounds. Their mentees get the best of both worlds.

If a field has an odd number of mentors, one team becomes a **team of 3** so nobody
is left alone.

---

## 3. Then we score every possible mentee–team match

For each mentee, and each mentor team, the computer gives a **compatibility score**
out of 100. The score is built from five things, and **each thing has a weight**
(how much it matters):

| What we compare | Weight | In plain words |
|---|---:|---|
| **Career field** | **42%** | Does the mentee's chosen field match the team's field? (biggest factor) |
| **Skills fit** | **22%** | Do the mentors' skills line up with the mentee's profile? |
| **Industry / background** | **16%** | Do they share a work industry (or are both freshers)? |
| **Work experience level** | **12%** | Are their years of experience similar? |
| **Hobbies & interests** | **8%** | Any shared interests, for personal rapport? (tie-breaker) |

A perfect match on the most important things scores high; a weak match scores low.
**Nothing is hidden** — for every assignment we can show *exactly* which of these five
reasons made it a good fit (that's the "Why" column in the output).

### One clever bit: the computer "understands" words, it doesn't just match them

For skills and hobbies, we don't require the *exact same words*. The system understands
**meaning**. So it knows that:
- "Financial Modelling" and "Equity Research" are related (both finance skills),
- "trekking" and "mountaineering" are related (both outdoorsy).

This is the modern AI part — it reads the text the way a person would, instead of only
catching identical words. (Last year's version only matched exact words and missed a lot.)

---

## 4. Then we make the assignment **fair and best-overall**

Here's the important difference from a naive approach.

A naive method goes mentor-by-mentor: the first team grabs its 4 favourite mentees,
the next team grabs from whoever's left, and so on. The **last** teams get stuck with
leftovers. That's unfair and gives a worse result overall.

Instead, we look at **everyone at once** and find the arrangement that gives the
**highest total happiness across all mentees together** — while keeping every team's
size balanced (no team gets 8 mentees while another gets 2). This is a well-known
"best overall assignment" technique used for exactly this kind of problem.

So: **everyone gets placed, loads stay even, and the overall fit is the best possible.**

---

## 5. What you get out

Two things, both human-readable:

- **Mentor Groups list** — every team, who's in it, their field, experience, industries.
- **Assignments list** — every mentee, which team they're in, the match score, and a
  one-line reason ("strong on career field, skills fit, shared interests").

---

## 6. "Is this an AI / deep-learning model?"

Partly — and honestly. Here's the straight answer you can give anyone who asks:

- The **AI part** is real: the system uses a modern language-understanding model to
  read skills, roles and hobbies by *meaning*, not just exact words.
- But we did **not** build a "deep-learning model that predicts the best match,"
  because that would need **historical records of past matches and whether they worked
  out** — and we don't have those. We only have this year's forms. A model trained on
  data that doesn't exist would just be guessing while *looking* scientific.
- So instead this is a **transparent scoring + fair-assignment system**: every decision
  can be explained, every weight can be shown, and nothing is a black box. That's the
  *right* tool for this job, and it's something you can confidently defend to faculty.

---

## 7. Want to change what matters most?

The five weights in Section 3 are just settings. If the team decides, say, that
**industry background should matter more** and hobbies less, we change two numbers and
re-run — the whole matching updates in seconds. Nothing else needs to be rebuilt.

---

### In one sentence
> We pair mentors to be a complementary team, score how well each mentee fits each
> team across five factors (with AI reading the text by meaning), then place everyone
> in the arrangement that's fairest and best overall — and we can explain every choice.
