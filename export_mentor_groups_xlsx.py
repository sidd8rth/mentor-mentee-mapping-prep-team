"""
Export PGDM'26 mentor groups (pairs) to a formatted Excel workbook.

Sheet 1 "Mentor Groups (pairs)" — one row per group, mentors side-by-side.
Sheet 2 "Mentors (flat)"        — one row per mentor, tagged with its group.

Run:  ./.venv/bin/python export_mentor_groups_xlsx.py
"""
import os, re
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

import mentor_match as mm

MENTOR_FILE = mm.DEFAULTS["m26"]
OUT = "output/PGDM26_Mentor_Groups.xlsx"

# ---- load + pair (reuse the engine) ----------------------------------------
mentors = mm.load_normalized(MENTOR_FILE, mm.MENTOR_SCHEMA, "mentors")
emb = mm.Embedder(mm.CONFIG["embedding_model"])
groups = mm.pair_mentors(mentors, emb, mm.CONFIG)

# ---- pull extra contact fields from the raw form (joined by email) ---------
raw = pd.read_excel(MENTOR_FILE)
def find(*kw):
    for c in raw.columns:
        n = re.sub(r"[^a-z0-9]+", " ", c.lower())
        if all(k in n for k in kw):
            return c
    return None
col_roll, col_wa, col_email = find("roll"), find("whatsapp"), find("email")
raw["_email"] = raw[col_email].astype(str).str.strip().str.lower()
extra = raw.set_index("_email")

def info(idx):
    r = mentors.iloc[idx]
    em = str(r["email"]).strip().lower()
    roll = wa = ""
    if em in extra.index:
        rr = extra.loc[em]
        rr = rr.iloc[0] if isinstance(rr, pd.DataFrame) else rr
        roll = mm.clean(rr.get(col_roll, "")) if col_roll else ""
        wa = mm.clean(rr.get(col_wa, "")) if col_wa else ""
    return {
        "name": mm.clean(r["name"]), "roll": roll, "email": mm.clean(r["email"]),
        "whatsapp": wa, "pref1": mm.clean(r["pref1"]), "pref2": mm.clean(r["pref2"]),
        "workex": float(r["workex"]), "industry": mm.clean(r["we1_industry"]),
        "role": mm.clean(r["we1_role"]), "skills": mm.clean(r["skills"]),
    }

FIELD_LABEL = {"CONSULTING": "Consulting/Strategy", "FINANCE": "Finance",
               "MARKETING": "Sales and Marketing", "PRODMAN": "ProdMan/IM/Analytics",
               "OPERATIONS": "Operations", "OTHER": "Other"}

# ---- styling helpers --------------------------------------------------------
HDR_FILL = PatternFill("solid", fgColor="1F3864")
SUB_FILL = PatternFill("solid", fgColor="2E5496")
M1_FILL  = PatternFill("solid", fgColor="DEEBF7")
M2_FILL  = PatternFill("solid", fgColor="E2EFDA")
M3_FILL  = PatternFill("solid", fgColor="FFF2CC")
ALT_FILL = PatternFill("solid", fgColor="F2F2F2")
WHITE_B  = Font(color="FFFFFF", bold=True, size=11)
BOLD     = Font(bold=True)
THIN     = Side(style="thin", color="BFBFBF")
BORDER   = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP     = Alignment(wrap_text=True, vertical="top")
CENTER   = Alignment(horizontal="center", vertical="center")

# ============================================================================
wb = Workbook()

# ---------- Sheet 1: groups as pairs ----------------------------------------
ws = wb.active
ws.title = "Mentor Groups (pairs)"
max_members = max(len(g["members"]) for g in groups)

per_mentor_cols = ["Name", "Roll No.", "WhatsApp", "Email",
                   "Work-Ex (mo)", "Last Industry", "Skills"]
# top header (group meta + mentor blocks)
ws.append([])  # placeholder, we'll write manually for the 2-row header
group_meta = ["Group ID", "Field", "Size", "Avg Work-Ex (mo)"]

# row 1: section banners ; row 2: column names
col = 1
for h in group_meta:
    ws.cell(1, col).value = "GROUP"
    ws.cell(2, col).value = h
    col += 1
member_fills = [M1_FILL, M2_FILL, M3_FILL]
for mi in range(max_members):
    start = col
    for h in per_mentor_cols:
        ws.cell(1, col).value = f"MENTOR {mi+1}"
        ws.cell(2, col).value = h
        col += 1
    # merge banner across this mentor block
    ws.merge_cells(start_row=1, start_column=start, end_row=1, end_column=col-1)
ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(group_meta))

# data rows
r = 3
for gi, g in enumerate(groups):
    members = [info(k) for k in g["members"]]
    row = [g["group_id"], FIELD_LABEL.get(g["field"], g["field"]),
           len(members), round(g["avg_exp"], 1)]
    for m in members:
        row += [m["name"], m["roll"], m["whatsapp"], m["email"],
                m["workex"], m["industry"], m["skills"]]
    for j, v in enumerate(row, start=1):
        ws.cell(r, j).value = v
    r += 1

# style headers
for c in range(1, col):
    ws.cell(1, c).fill = HDR_FILL; ws.cell(1, c).font = WHITE_B; ws.cell(1, c).alignment = CENTER
    ws.cell(2, c).fill = SUB_FILL; ws.cell(2, c).font = WHITE_B; ws.cell(2, c).alignment = CENTER
# style body + per-mentor block shading
n_meta = len(group_meta); block = len(per_mentor_cols)
for rr in range(3, r):
    for c in range(1, col):
        cell = ws.cell(rr, c)
        cell.border = BORDER; cell.alignment = WRAP
        if c <= n_meta:
            cell.fill = ALT_FILL if rr % 2 else PatternFill("solid", fgColor="FFFFFF")
            if c == 1: cell.font = BOLD
        else:
            mblock = (c - n_meta - 1) // block
            cell.fill = member_fills[mblock % len(member_fills)]
ws.freeze_panes = "A3"
ws.auto_filter.ref = f"A2:{get_column_letter(col-1)}{r-1}"
# column widths
widths = [10, 20, 6, 16] + ([18, 12, 16, 30, 12, 20, 40] * max_members)
for i, w in enumerate(widths[:col-1], start=1):
    ws.column_dimensions[get_column_letter(i)].width = w
ws.row_dimensions[1].height = 18; ws.row_dimensions[2].height = 28

# ---------- Sheet 2: flat list ----------------------------------------------
ws2 = wb.create_sheet("Mentors (flat)")
flat_cols = ["Group ID", "Field", "Mentor #", "Name", "Roll No.", "WhatsApp",
             "Email", "Work-Ex (mo)", "Last Industry", "Last Role", "Skills"]
ws2.append(flat_cols)
for g in groups:
    for k, idx in enumerate(g["members"], start=1):
        m = info(idx)
        ws2.append([g["group_id"], FIELD_LABEL.get(g["field"], g["field"]), k,
                    m["name"], m["roll"], m["whatsapp"], m["email"],
                    m["workex"], m["industry"], m["role"], m["skills"]])
for c in range(1, len(flat_cols)+1):
    ws2.cell(1, c).fill = HDR_FILL; ws2.cell(1, c).font = WHITE_B; ws2.cell(1, c).alignment = CENTER
for rr in range(2, ws2.max_row+1):
    for c in range(1, len(flat_cols)+1):
        ws2.cell(rr, c).border = BORDER; ws2.cell(rr, c).alignment = WRAP
        if rr % 2: ws2.cell(rr, c).fill = ALT_FILL
for i, w in enumerate([10,20,9,18,12,16,30,12,20,22,40], start=1):
    ws2.column_dimensions[get_column_letter(i)].width = w
ws2.freeze_panes = "A2"; ws2.auto_filter.ref = f"A1:{get_column_letter(len(flat_cols))}{ws2.max_row}"

os.makedirs("output", exist_ok=True)
wb.save(OUT)
pairs = sum(1 for g in groups if len(g["members"]) == 2)
trios = sum(1 for g in groups if len(g["members"]) == 3)
print(f"\nSaved {OUT}")
print(f"  {len(groups)} groups  ({pairs} pairs, {trios} trios)  covering {len(mentors)} mentors")
