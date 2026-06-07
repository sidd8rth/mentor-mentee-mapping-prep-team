"""
MDI Prep Team — Mentor ⇄ Mentee Matching Engine
================================================

What this is (and isn't)
------------------------
This is NOT a supervised "deep learning" classifier, because the historical data
contains no ground-truth labels (nowhere is it recorded who was mapped to whom last
year, let alone whether those matches were *good*). Training a neural net on absent
labels would just learn noise.

Instead this is the correct formulation for the problem:

    1. PAIR mentors into groups of 2 (occasionally 3 to absorb an odd one), choosing
       pairs that are COMPLEMENTARY to each other so each group of mentees gets broad
       coverage instead of two mentors who know the same thing.
    2. SCORE every (mentee, group) pair on an interpretable compatibility function
       (career field, industry & work-ex, skills, hobbies).
    3. ASSIGN mentees to groups with a GLOBAL OPTIMAL solver (min-cost assignment),
       so the *overall* allocation is best — not greedy first-come-first-served like
       last year's code.

Where deep learning legitimately helps and IS used: free-text fields (skills,
job roles, hobbies, certifications, specializations) are compared with NEURAL
SENTENCE EMBEDDINGS (sentence-transformers / MiniLM), so "Financial Modeling"
matches "Equity Research" even with zero shared words. Falls back to TF-IDF if the
embedding model isn't available.

Every weight is a named constant in CONFIG below — tune and re-run.

Usage
-----
    # Validate the whole pipeline on last year's data:
    python mentor_match.py --validate

    # Form this year's mentor groups now (mentee form still filling):
    python mentor_match.py --mentors "PG '26 ... Interest ....xlsx" --groups-only

    # Full run once the PG'26 mentee form is populated:
    python mentor_match.py \
        --mentors "PG '26 ... Interest ....xlsx" \
        --mentees "PGDM '26 Batch Details ....xlsx" \
        --out output/pg26
"""
from __future__ import annotations
import argparse, os, re, sys, textwrap
import numpy as np
import pandas as pd

# ----------------------------------------------------------------------------
# CONFIG — everything tunable lives here
# ----------------------------------------------------------------------------
CONFIG = {
    # How much each factor counts when scoring a mentee against a mentor-group.
    # (career field is strongest; hobbies is a gentle tie-breaker.)
    "weights": {
        "field":    0.42,   # mentee's preferred specialization vs group's field
        "industry": 0.16,   # shared work industry / fresher-with-fresher
        "workex":   0.12,   # closeness of work experience (months)
        "skills":   0.22,   # semantic match: group skills vs mentee profile  (EMBEDDINGS)
        "hobbies":  0.08,   # semantic match of hobbies                       (EMBEDDINGS)
    },
    # How much each factor counts when deciding which two mentors COMPLEMENT
    # each other (higher = more internally diverse pair = better for mentees).
    "pairing_weights": {
        "skills_diversity":   0.45,   # different skill sets               (EMBEDDINGS)
        "industry_diversity": 0.30,   # different industries
        "workex_spread":      0.25,   # a senior + a junior brings range
    },
    "workex_scale_months": 24.0,   # work-ex gap of this many months -> score ~0
    "sim_scale": 0.50,             # embedding cosine of this -> mapped to 1.0
    "pair_size": 2,                # mentors per group (odd leftover -> a group of 3)
    "embedding_model": "all-MiniLM-L6-v2",
    "random_seed": 42,
}

# Canonical career-field buckets (mentor taxonomy). Mentee preferences are mapped
# into the same buckets so the two sides are comparable.
def canon_field(text):
    t = str(text).lower()
    if not t.strip() or t in ("nan", "na", "none"):
        return None
    if "consult" in t or "strateg" in t:                 return "CONSULTING"
    if "financ" in t:                                    return "FINANCE"
    if "market" in t or "sales" in t:                    return "MARKETING"
    if "prod" in t or "analyt" in t or "im/" in t or t.strip() == "im": return "PRODMAN"
    if "oper" in t:                                       return "OPERATIONS"
    return "OTHER"

# ----------------------------------------------------------------------------
# Column resolver — tolerant to the wording drift between PG'25 and PG'26 forms
# ----------------------------------------------------------------------------
def _norm(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()

# canonical_name -> list of alias keyword-sets (a column matches if it contains
# ALL keywords of any one set, after normalization).
MENTOR_SCHEMA = {
    "email":        [["email"]],
    "name":         [["full name"]],
    "pref1":        [["preference 1", "mentoring"], ["field comfortable mentoring preference 1"]],
    "pref2":        [["preference 2", "mentoring"]],
    "skills":       [["skills", "topics", "confident"]],
    "certs":        [["professional certification"]],
    "grad_degree":  [["graduation degree"]],
    "grad_spec":    [["graduation special"]],
    "workex":       [["total work experience", "months"]],
    "we1_org":      [["organi", "experience 1"]],
    "we1_industry": [["industry", "experience 1"]],
    "we1_role":     [["job role", "experience 1"]],
    "we2_org":      [["organi", "experience 2"]],
    "we2_industry": [["industry", "experience 2"]],
    "we2_role":     [["job role", "experience 2"]],
    "hobbies":      [["hobb"]],
}
MENTEE_SCHEMA = {
    "email":        [["email"]],
    "name":         [["full name"]],
    "pref1":        [["prefered specialization 1"], ["preferred specialization 1"]],
    "pref2":        [["prefered specialization 2"], ["preferred specialization 2"]],
    "certs":        [["professional certification"]],
    "grad_degree":  [["graduation degree"]],
    "grad_spec":    [["graduation special"]],
    "pg_spec":      [["post graduation special"]],
    "workex":       [["total work experience", "months"]],
    "we1_company":  [["company name of work experience 1"]],
    "we1_role":     [["role in the organization"]],     # first match = WE1
    "we1_industry": [["industry of work experience 1"]],
    "we2_company":  [["company name of work experience 2"]],
    "we2_industry": [["industry of work experience 2"]],
    "hobbies":      [["hobb"]],
    "achievements": [["achievement"]],
}

def resolve_columns(df, schema):
    norm_cols = [(c, _norm(c)) for c in df.columns]
    used = set()
    out = {}
    for canon, alias_sets in schema.items():
        found = None
        for aset in alias_sets:
            for c, nc in norm_cols:
                if c in used:
                    continue
                if all(kw in nc for kw in aset):
                    found = c
                    break
            if found:
                break
        if found:
            out[canon] = found
            used.add(found)
        else:
            out[canon] = None
    return out

def load_normalized(path, schema, kind):
    df = pd.read_excel(path)
    cols = resolve_columns(df, schema)
    out = pd.DataFrame()
    for canon, actual in cols.items():
        out[canon] = df[actual] if actual is not None else np.nan
    out["workex"] = pd.to_numeric(out["workex"], errors="coerce").fillna(0.0)
    # data-quality safeguard: drop duplicate form submissions (same email)
    before = len(out)
    if out["email"].notna().any():
        em = out["email"].astype(str).str.strip().str.lower()
        out = out[~(em.duplicated(keep="first") & (em != "") & (em != "nan"))].reset_index(drop=True)
    dupes = before - len(out)
    # report what resolved
    missing = [k for k, v in cols.items() if v is None]
    print(f"  [{kind}] {len(out)} rows"
          + (f" (dropped {dupes} duplicate-email submissions)" if dupes else "")
          + f" | resolved {len(schema)-len(missing)}/{len(schema)} columns"
          + (f" | MISSING: {missing}" if missing else ""))
    return out

def clean(x):
    if pd.isna(x):
        return ""
    s = str(x).strip()
    return "" if s.lower() in ("na", "nan", "none", "n/a", "-") else s

# ----------------------------------------------------------------------------
# Text embedder — neural sentence embeddings, TF-IDF fallback
# ----------------------------------------------------------------------------
class Embedder:
    def __init__(self, model_name):
        self.kind = None
        self._cache = {}
        try:
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer(model_name)
            self.kind = "neural"
            print(f"  [embedder] neural sentence embeddings: {model_name}")
        except Exception as e:
            from sklearn.feature_extraction.text import TfidfVectorizer
            self._tfidf = TfidfVectorizer()
            self.kind = "tfidf"
            print(f"  [embedder] sentence-transformers unavailable ({type(e).__name__}); "
                  f"falling back to TF-IDF")

    def encode(self, texts):
        texts = [t if t.strip() else " " for t in texts]
        if self.kind == "neural":
            return np.asarray(self.model.encode(texts, normalize_embeddings=True,
                                                show_progress_bar=False))
        # tfidf: fit on this batch (used per-field, consistent space)
        m = self._tfidf.fit_transform(texts).toarray()
        norms = np.linalg.norm(m, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return m / norms

def cos_to_score(cos, scale):
    """Map a cosine similarity (~[-0.1,0.6]) to a [0,1] feature value."""
    return float(np.clip(cos / scale, 0.0, 1.0))

# ----------------------------------------------------------------------------
# Stage 1 — pair mentors into complementary groups (within the same field)
# ----------------------------------------------------------------------------
def mentor_text_skills(m):
    return " ; ".join(filter(None, [
        clean(m.skills), clean(m.we1_role), clean(m.we2_role),
        clean(m.we1_industry), clean(m.we2_industry), clean(m.certs)]))

def mentor_text_hobbies(m):
    return clean(m.hobbies)

def pair_mentors(mentors, emb, cfg):
    import networkx as nx
    pw = cfg["pairing_weights"]
    skills_vecs = emb.encode([mentor_text_skills(m) for m in mentors.itertuples()])
    fields = [canon_field(m.pref1) or "OTHER" for m in mentors.itertuples()]
    exps = mentors["workex"].to_numpy()
    inds = [canon_field(m.we1_industry) or clean(m.we1_industry).lower() for m in mentors.itertuples()]

    # bucket mentor row-indices by field
    buckets = {}
    for i, f in enumerate(fields):
        buckets.setdefault(f, []).append(i)

    groups = []
    for field, idxs in buckets.items():
        if len(idxs) == 1:
            groups.append(idxs)        # lone mentor in a field -> singleton group
            continue
        G = nx.Graph()
        G.add_nodes_from(idxs)
        for a in range(len(idxs)):
            for b in range(a + 1, len(idxs)):
                i, j = idxs[a], idxs[b]
                skills_div = 1.0 - cos_to_score(float(skills_vecs[i] @ skills_vecs[j]), cfg["sim_scale"])
                industry_div = 1.0 if inds[i] != inds[j] else 0.0
                workex_div = float(np.clip(abs(exps[i]-exps[j]) / cfg["workex_scale_months"], 0, 1))
                w = (pw["skills_diversity"] * skills_div +
                     pw["industry_diversity"] * industry_div +
                     pw["workex_spread"] * workex_div)
                G.add_edge(i, j, weight=w + 1e-6)  # +eps so every edge can be chosen
        matching = nx.max_weight_matching(G, maxcardinality=True)
        matched = set()
        for i, j in matching:
            groups.append([i, j]); matched.update([i, j])
        leftover = [i for i in idxs if i not in matched]
        # absorb an odd leftover into the most-complementary existing pair (-> trio)
        for lo in leftover:
            candidates = [g for g in groups
                          if len(g) == 2 and all(fields[k] == field for k in g)]
            if not candidates:
                groups.append([lo])          # nothing to merge into; lone group
                continue
            best_g = max(candidates, key=lambda g: np.mean(
                [1.0 - cos_to_score(float(skills_vecs[lo] @ skills_vecs[k]), cfg["sim_scale"])
                 for k in g]))
            best_g.append(lo)

    # build group profiles
    profiles = []
    for gi, members in enumerate(groups):
        rows = [mentors.iloc[k] for k in members]
        mem_fields = [canon_field(r.pref1) for r in rows if canon_field(r.pref1)]
        sec = set(filter(None, [canon_field(r.pref1) for r in rows] +
                                [canon_field(r.pref2) for r in rows]))
        profiles.append({
            "group_id": f"G{gi+1:03d}",
            "members": members,
            "names": [clean(r["name"]) for r in rows],
            "emails": [clean(r["email"]) for r in rows],
            "field": max(set(mem_fields), key=mem_fields.count) if mem_fields else "OTHER",
            "secondary_fields": sec,
            "avg_exp": float(np.mean([r.workex for r in rows])),
            "has_fresher": any(float(r.workex) == 0 for r in rows),
            "industries": set(filter(None, [clean(r.we1_industry).lower() for r in rows] +
                                            [clean(r.we2_industry).lower() for r in rows])),
            "skills_text": " ; ".join(mentor_text_skills(r) for r in rows),
            "hobbies_text": " ; ".join(filter(None, [mentor_text_hobbies(r) for r in rows])),
        })
    return profiles

# ----------------------------------------------------------------------------
# Stage 2 — score every mentee against every group
# ----------------------------------------------------------------------------
def mentee_profile_text(m):
    return " ; ".join(filter(None, [
        clean(m.grad_spec), clean(getattr(m, "pg_spec", "")), clean(m.we1_role),
        clean(m.we1_industry), clean(m.we2_industry), clean(m.certs),
        clean(m.pref1), clean(m.pref2)]))

def score_all(mentees, groups, emb, cfg, has_pref):
    W = dict(cfg["weights"])
    if not has_pref:                       # last year's batch form had no preference
        W.pop("field")
        s = sum(W.values()); W = {k: v / s for k, v in W.items()}

    n_m, n_g = len(mentees), len(groups)
    # batched embeddings
    mentee_prof = emb.encode([mentee_profile_text(m) for m in mentees.itertuples()])
    group_prof  = emb.encode([g["skills_text"] for g in groups])
    mentee_hob  = emb.encode([clean(m.hobbies) for m in mentees.itertuples()])
    group_hob   = emb.encode([g["hobbies_text"] for g in groups])

    skills_sim  = mentee_prof @ group_prof.T          # n_m x n_g cosine
    hob_sim     = mentee_hob  @ group_hob.T

    feats = {k: np.zeros((n_m, n_g)) for k in ("field", "industry", "workex", "skills", "hobbies")}
    sc = cfg["sim_scale"]

    for i, m in enumerate(mentees.itertuples()):
        mp1, mp2 = canon_field(m.pref1), canon_field(m.pref2)
        m_inds = set(filter(None, [clean(m.we1_industry).lower(), clean(m.we2_industry).lower()]))
        m_exp = float(m.workex)
        for j, g in enumerate(groups):
            # field
            if has_pref:
                if   mp1 and mp1 == g["field"]:                 feats["field"][i, j] = 1.0
                elif mp2 and mp2 == g["field"]:                 feats["field"][i, j] = 0.65
                elif mp1 and mp1 in g["secondary_fields"]:      feats["field"][i, j] = 0.50
                elif mp2 and mp2 in g["secondary_fields"]:      feats["field"][i, j] = 0.30
            # industry
            if m_inds & g["industries"]:
                feats["industry"][i, j] = 1.0
            elif (not m_inds or m_exp == 0) and g["has_fresher"]:
                feats["industry"][i, j] = 0.6
            # workex closeness
            feats["workex"][i, j] = 1.0 - float(np.clip(
                abs(m_exp - g["avg_exp"]) / cfg["workex_scale_months"], 0, 1))
            # embedding features
            feats["skills"][i, j]  = cos_to_score(skills_sim[i, j], sc)
            feats["hobbies"][i, j] = cos_to_score(hob_sim[i, j], sc)

    total = np.zeros((n_m, n_g))
    for k, w in W.items():
        total += w * feats[k]
    return total, feats, W

# ----------------------------------------------------------------------------
# Stage 3 — global optimal assignment (balanced capacities)
# ----------------------------------------------------------------------------
def assign(score, groups):
    from scipy.optimize import linear_sum_assignment
    n_m, n_g = score.shape
    base, rem = divmod(n_m, n_g)
    caps = [base + (1 if k < rem else 0) for k in range(n_g)]   # balanced load
    # expand each group into `cap` slots
    slot_group, cols = [], []
    for j, c in enumerate(caps):
        for _ in range(max(c, 0)):
            slot_group.append(j); cols.append(score[:, j])
    cost = -np.column_stack(cols) if cols else np.zeros((n_m, 0))
    rows, scols = linear_sum_assignment(cost)
    assignment = {}
    for r, sc in zip(rows, scols):
        assignment[r] = slot_group[sc]
    return assignment, caps

# ----------------------------------------------------------------------------
# Explanations + output
# ----------------------------------------------------------------------------
def reason(feats, i, j, W):
    bits = []
    label = {"field": "career field", "industry": "industry/background",
             "workex": "work-ex level", "skills": "skills fit", "hobbies": "shared interests"}
    for k in sorted(W, key=lambda k: -W[k] * feats[k][i, j]):
        v = feats[k][i, j]
        if v >= 0.5:
            bits.append(f"{label[k]} ({v:.2f})")
    return "strong on " + ", ".join(bits) if bits else "best available fit"

def write_outputs(mentees, groups, assignment, score, feats, W, out_prefix):
    os.makedirs(os.path.dirname(out_prefix) or ".", exist_ok=True)
    # group roster
    roster = pd.DataFrame([{
        "Group_ID": g["group_id"], "Field": g["field"],
        "Mentor_1": g["names"][0] if len(g["names"]) > 0 else "",
        "Mentor_2": g["names"][1] if len(g["names"]) > 1 else "",
        "Mentor_3": g["names"][2] if len(g["names"]) > 2 else "",
        "Avg_WorkEx_months": round(g["avg_exp"], 1),
        "Industries": ", ".join(sorted(i for i in g["industries"] if i)),
    } for g in groups])
    roster.to_csv(f"{out_prefix}_mentor_groups.csv", index=False)

    rows = []
    for i in range(len(mentees)):
        if i not in assignment:
            continue
        j = assignment[i]; g = groups[j]; m = mentees.iloc[i]
        rows.append({
            "Group_ID": g["group_id"], "Group_Field": g["field"],
            "Mentors": " & ".join(g["names"]),
            "Mentor_Emails": " ; ".join(g["emails"]),
            "Mentee_Name": clean(m["name"]), "Mentee_Email": clean(m["email"]),
            "Mentee_Pref1": clean(m["pref1"]), "Mentee_WorkEx_months": float(m["workex"]),
            "Mentee_Industry": clean(m["we1_industry"]),
            "Match_Score": round(float(score[i, j]), 4),
            "Why": reason(feats, i, j, W),
        })
    cols = ["Group_ID", "Group_Field", "Mentors", "Mentor_Emails", "Mentee_Name",
            "Mentee_Email", "Mentee_Pref1", "Mentee_WorkEx_months", "Mentee_Industry",
            "Match_Score", "Why"]
    df = pd.DataFrame(rows, columns=cols)
    if len(df):
        df = df.sort_values(["Group_ID", "Match_Score"], ascending=[True, False])
    df.to_csv(f"{out_prefix}_assignments.csv", index=False)
    return roster, df

# ----------------------------------------------------------------------------
# Quality report (sanity validation — no ground truth exists)
# ----------------------------------------------------------------------------
def quality_report(df, roster, groups, assignment, score, feats, W, has_pref):
    n = len(df)
    sizes = df["Group_ID"].value_counts()
    print("\n" + "=" * 64)
    print("QUALITY REPORT  (sanity checks — no historical ground truth exists)")
    print("=" * 64)
    print(f"  mentees assigned     : {n}")
    print(f"  mentor groups        : {len(groups)}  "
          f"(pairs={sum(1 for g in groups if len(g['members'])==2)}, "
          f"trios={sum(1 for g in groups if len(g['members'])==3)}, "
          f"singles={sum(1 for g in groups if len(g['members'])==1)})")
    print(f"  group load (mentees) : min={sizes.min()}  max={sizes.max()}  "
          f"mean={sizes.mean():.1f}")
    print(f"  avg match score      : {df['Match_Score'].mean():.3f}  "
          f"(median {df['Match_Score'].median():.3f}, "
          f"p10 {df['Match_Score'].quantile(.1):.3f})")
    if has_pref:
        fld = np.mean([feats["field"][i, assignment[i]] >= 1.0 for i in assignment])
        print(f"  exact field match    : {fld*100:.1f}% of mentees got their 1st-choice field")
    ind = np.mean([feats["industry"][i, assignment[i]] >= 1.0 for i in assignment])
    print(f"  industry overlap     : {ind*100:.1f}% share an industry with a mentor")
    gaps = [abs(df.iloc[k]['Mentee_WorkEx_months'] - roster.set_index('Group_ID')
                .loc[df.iloc[k]['Group_ID'], 'Avg_WorkEx_months']) for k in range(len(df))]
    print(f"  avg work-ex gap      : {np.mean(gaps):.1f} months")
    print(f"  weights used         : " + ", ".join(f"{k}={v:.2f}" for k, v in W.items()))

# ----------------------------------------------------------------------------
# Pipeline driver
# ----------------------------------------------------------------------------
def run(mentor_path, mentee_path, out_prefix, cfg, groups_only=False):
    np.random.seed(cfg["random_seed"])
    print(f"\n>>> Loading data")
    mentors = load_normalized(mentor_path, MENTOR_SCHEMA, "mentors")
    emb = Embedder(cfg["embedding_model"])

    print(f">>> Stage 1: pairing mentors into complementary groups")
    groups = pair_mentors(mentors, emb, cfg)
    print(f"    formed {len(groups)} groups across fields: "
          + ", ".join(f"{f}={sum(1 for g in groups if g['field']==f)}"
                      for f in sorted({g['field'] for g in groups})))

    if groups_only or mentee_path is None:
        os.makedirs(os.path.dirname(out_prefix) or ".", exist_ok=True)
        write_outputs(pd.DataFrame(columns=["name","email","pref1","workex","we1_industry"]),
                      groups, {}, np.zeros((0, len(groups))),
                      {k: np.zeros((0, len(groups))) for k in cfg["weights"]},
                      cfg["weights"], out_prefix)
        print(f"\n[groups-only] wrote {out_prefix}_mentor_groups.csv "
              f"({len(groups)} groups, ready for mentees).")
        return

    mentees = load_normalized(mentee_path, MENTEE_SCHEMA, "mentees")
    if len(mentees) == 0:
        print("\n!! Mentee sheet is empty — nothing to assign yet.")
        print("   Mentor groups are formed; re-run once the PG'26 mentee form is filled.")
        write_outputs(mentees, groups, {}, np.zeros((0, len(groups))),
                      {k: np.zeros((0, len(groups))) for k in cfg["weights"]},
                      cfg["weights"], out_prefix)
        return

    has_pref = mentees["pref1"].notna().any()
    print(f">>> Stage 2: scoring {len(mentees)} mentees x {len(groups)} groups "
          f"(mentee preference present: {has_pref})")
    score, feats, W = score_all(mentees, groups, emb, cfg, has_pref)

    print(f">>> Stage 3: global optimal assignment (balanced capacities)")
    assignment, caps = assign(score, groups)

    roster, df = write_outputs(mentees, groups, assignment, score, feats, W, out_prefix)
    quality_report(df, roster, groups, assignment, score, feats, W, has_pref)
    print(f"\nWrote:\n  {out_prefix}_mentor_groups.csv\n  {out_prefix}_assignments.csv")

# ----------------------------------------------------------------------------
DOWNLOADS = os.path.expanduser("~/Downloads")
DEFAULTS = {
    "m26": f"{DOWNLOADS}/PG '26 _ Mentorship Interest Form _ PGDM (Responses).xlsx",
    "b26": f"{DOWNLOADS}/PGDM '26 Batch Details (Responses).xlsx",
    "m25": f"{DOWNLOADS}/PG '25 _ Mentorship Interest Form _ PGDM (Responses).xlsx",
    "b25": f"{DOWNLOADS}/PGDM '25 Batch Details (Responses).xlsx",
}

def main():
    ap = argparse.ArgumentParser(description="MDI mentor-mentee matching engine")
    ap.add_argument("--mentors"); ap.add_argument("--mentees")
    ap.add_argument("--out", default="output/run")
    ap.add_argument("--groups-only", action="store_true")
    ap.add_argument("--validate", action="store_true",
                    help="run end-to-end on last year's (PG'25) data")
    a = ap.parse_args()

    if a.validate:
        print("#" * 64 + "\n# VALIDATION RUN on PG'25 historical data\n" + "#" * 64)
        run(DEFAULTS["m25"], DEFAULTS["b25"], "output/pg25_validation", CONFIG)
        return
    mentors = a.mentors or DEFAULTS["m26"]
    mentees = a.mentees or (None if a.groups_only else DEFAULTS["b26"])
    run(mentors, mentees, a.out, CONFIG, groups_only=a.groups_only)

if __name__ == "__main__":
    main()
