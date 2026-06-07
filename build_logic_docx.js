const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  Header, Footer, AlignmentType, LevelFormat, HeadingLevel, BorderStyle,
  WidthType, ShadingType, VerticalAlign, PageNumber,
} = require("docx");

const NAVY = "1F3864", BLUE = "2E5496", LIGHT = "DEEBF7", GREEN = "E2EFDA";
const GREY = "F2F2F2", ACCENT = "C00000";

// ---- helpers ----------------------------------------------------------------
const H1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)] });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const P  = (runs, opts = {}) => new Paragraph({
  spacing: { after: 120, line: 276 },
  children: Array.isArray(runs) ? runs : [new TextRun(runs)], ...opts,
});
const bullet = (runs) => new Paragraph({
  numbering: { reference: "bullets", level: 0 }, spacing: { after: 80, line: 276 },
  children: Array.isArray(runs) ? runs : [new TextRun(runs)],
});
const t = (text, o = {}) => new TextRun({ text, ...o });

// callout box (single-cell shaded table)
const callout = (children, fill = LIGHT, bar = BLUE) => new Table({
  width: { size: 9360, type: WidthType.DXA }, columnWidths: [9360],
  rows: [new TableRow({ children: [new TableCell({
    width: { size: 9360, type: WidthType.DXA },
    shading: { fill, type: ShadingType.CLEAR },
    borders: {
      top: { style: BorderStyle.NONE }, bottom: { style: BorderStyle.NONE },
      right: { style: BorderStyle.NONE },
      left: { style: BorderStyle.SINGLE, size: 24, color: bar },
    },
    margins: { top: 120, bottom: 120, left: 200, right: 200 },
    children,
  })] })],
});

// ---- weights table ----------------------------------------------------------
const wRow = (what, weight, plain, head = false) => new TableRow({
  tableHeader: head,
  children: [
    [what, 4800], [weight, 1200], [plain, 3360],
  ].map(([txt, w], i) => new TableCell({
    width: { size: w, type: WidthType.DXA },
    shading: { fill: head ? NAVY : "FFFFFF", type: ShadingType.CLEAR },
    verticalAlign: VerticalAlign.CENTER,
    margins: { top: 80, bottom: 80, left: 120, right: 120 },
    borders: {
      top: { style: BorderStyle.SINGLE, size: 1, color: "BFBFBF" },
      bottom: { style: BorderStyle.SINGLE, size: 1, color: "BFBFBF" },
      left: { style: BorderStyle.SINGLE, size: 1, color: "BFBFBF" },
      right: { style: BorderStyle.SINGLE, size: 1, color: "BFBFBF" },
    },
    children: [new Paragraph({
      alignment: i === 1 ? AlignmentType.CENTER : AlignmentType.LEFT,
      children: [new TextRun({ text: txt, bold: head, color: head ? "FFFFFF" : "000000" })],
    })],
  })),
});

const weightsTable = new Table({
  width: { size: 9360, type: WidthType.DXA }, columnWidths: [4800, 1200, 3360],
  rows: [
    wRow("What we compare", "Weight", "In plain words", true),
    wRow("Career field", "42%", "Does the mentee’s chosen field match the team’s field? (biggest factor)"),
    wRow("Skills fit", "22%", "Do the mentors’ skills line up with the mentee’s profile?"),
    wRow("Industry / background", "16%", "Do they share a work industry (or are both freshers)?"),
    wRow("Work experience level", "12%", "Are their years of experience similar?"),
    wRow("Hobbies & interests", "8%", "Any shared interests, for rapport? (tie-breaker)"),
  ],
});

// ---- document ---------------------------------------------------------------
const doc = new Document({
  creator: "MDI Prep Team",
  title: "How the Mentor–Mentee Matching Works",
  styles: {
    default: { document: { run: { font: "Calibri", size: 22 } } },
    paragraphStyles: [
      { id: "Title", name: "Title", basedOn: "Normal", next: "Normal",
        run: { size: 44, bold: true, color: NAVY, font: "Calibri" },
        paragraph: { spacing: { after: 60 } } },
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 30, bold: true, color: NAVY, font: "Calibri" },
        paragraph: { spacing: { before: 280, after: 140 }, outlineLevel: 0,
          border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: BLUE, space: 4 } } } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 24, bold: true, color: BLUE, font: "Calibri" },
        paragraph: { spacing: { before: 180, after: 100 }, outlineLevel: 1 } },
    ],
  },
  numbering: {
    config: [{
      reference: "bullets",
      levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 600, hanging: 280 } } } }],
    }],
  },
  sections: [{
    properties: {
      page: { size: { width: 12240, height: 15840 },
        margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 } },
    },
    footers: { default: new Footer({ children: [new Paragraph({
      alignment: AlignmentType.CENTER,
      children: [new TextRun({ text: "MDI Prep Team · Mentor–Mentee Matching · Page ", size: 16, color: "808080" }),
                 new TextRun({ children: [PageNumber.CURRENT], size: 16, color: "808080" })],
    })] }) },
    children: [
      new Paragraph({ style: "Title", children: [t("How the Mentor–Mentee Matching Works")] }),
      new Paragraph({ spacing: { after: 240 },
        children: [t("A plain-English explainer — no tech background needed", { italics: true, color: "808080", size: 24 })] }),
      P([t("This document explains, in simple terms, how we decide which mentors go together and which mentees get assigned to them. No code, no jargon. If someone asks “how did the computer decide this?”, this is the answer.")]),

      H1("1. The goal"),
      P("Every year we have:"),
      bullet([t("Mentors", { bold: true }), t(" — seniors who volunteered to guide juniors (they fill the Interest Form).")]),
      bullet([t("Mentees", { bold: true }), t(" — the incoming batch (they fill the Batch Details form).")]),
      P("We need to:"),
      new Paragraph({ numbering: { reference: "bullets", level: 0 }, children: [t("Put mentors into small teams of 2 (sometimes 3).")] }),
      new Paragraph({ numbering: { reference: "bullets", level: 0 }, children: [t("Give each team a handful of mentees (about 4–5 each).")] }),
      new Paragraph({ numbering: { reference: "bullets", level: 0 }, spacing: { after: 120 }, children: [t("Do this so that, as much as possible, each mentee gets mentors who fit their interests and background.")] }),
      callout([P([t("Think of it like seating people at dinner tables so everyone has the best possible conversation — except we do it with maths so it’s fair and consistent for hundreds of people at once.", { italics: true })], { spacing: { after: 0 } })], GREY, BLUE),

      H1("2. First we pair up the mentors (teams of 2)"),
      P("We don’t pair mentors randomly. Two rules:"),
      P([t("Rule A — Same field. ", { bold: true }), t("Both mentors in a team mentor the same area (e.g. both Consulting, or both Finance). A mentee who wants Finance lands with two Finance people.")]),
      P([t("Rule B — But different from each other. ", { bold: true }), t("Within that field, we deliberately pick two people who are not clones. We look for:")]),
      bullet([t("Different industries", { bold: true }), t(" (e.g. one from Banking, one from IT)")]),
      bullet([t("Different skills", { bold: true }), t(" (one strong in Excel modelling, the other in strategy)")]),
      bullet([t("A spread of experience", { bold: true }), t(" (e.g. one with 2 years, one with 4 years)")]),
      P([t("Why? ", { bold: true }), t("A mentee with two identical mentors learns one perspective twice. A mentee with two complementary mentors gets twice the range — more industries, more skills, more advice.")]),
      callout([P([t("Example: ", { bold: true, color: ACCENT }), t("Group G002 puts a mentor with 4+ years in Manufacturing together with a mentor with 2 years in Banking — both Consulting-focused, but very different backgrounds. Their mentees get the best of both worlds.")], { spacing: { after: 0 } })], GREEN, "2E7D32"),
      P([t("If a field has an odd number of mentors, one team becomes a team of 3 so nobody is left alone.")], { spacing: { before: 120 } }),

      H1("3. Then we score every possible mentee–team match"),
      P("For each mentee and each mentor team, the computer gives a compatibility score out of 100. It is built from five things, and each has a weight (how much it matters):"),
      weightsTable,
      P("A perfect match on the most important things scores high; a weak match scores low. Nothing is hidden — for every assignment we can show exactly which of these five reasons made it a good fit (the “Why” column in the output).", { spacing: { before: 160 } }),
      H2("One clever bit: the computer understands words, it doesn’t just match them"),
      P("For skills and hobbies, we don’t require the exact same words — the system understands meaning. So it knows that:"),
      bullet([t("“Financial Modelling” and “Equity Research” are related (both finance skills),")]),
      bullet([t("“trekking” and “mountaineering” are related (both outdoorsy).")]),
      P("This is the modern AI part — it reads text the way a person would, instead of only catching identical words. (Last year’s version only matched exact words and missed a lot.)"),

      H1("4. Then we make the assignment fair and best-overall"),
      P("Here’s the important difference from a naive approach."),
      P("A naive method goes mentor-by-mentor: the first team grabs its favourite mentees, the next grabs from whoever’s left, and so on. The last teams get stuck with leftovers. That’s unfair and gives a worse result overall."),
      P([t("Instead, we look at "), t("everyone at once", { bold: true }), t(" and find the arrangement that gives the highest total fit across all mentees together — while keeping every team’s size balanced (no team gets 8 while another gets 2).")]),
      callout([P([t("Everyone gets placed, loads stay even, and the overall fit is the best possible.", { bold: true })], { spacing: { after: 0 } })], LIGHT, BLUE),

      H1("5. What you get out"),
      P("Two things, both human-readable:"),
      bullet([t("Mentor Groups list", { bold: true }), t(" — every team, who’s in it, their field, experience, industries.")]),
      bullet([t("Assignments list", { bold: true }), t(" — every mentee, their team, the match score, and a one-line reason.")]),

      H1("6. “Is this an AI / deep-learning model?”"),
      P("Partly — and honestly. Here’s the straight answer you can give anyone who asks:"),
      bullet([t("The AI part is real:", { bold: true }), t(" the system uses a modern language-understanding model to read skills, roles and hobbies by meaning, not just exact words.")]),
      bullet([t("But we did not build a black-box “model that predicts the best match,”", { bold: true }), t(" because that would need historical records of past matches and whether they worked out — and we don’t have those. A model trained on data that doesn’t exist would just be guessing while looking scientific.")]),
      bullet([t("So instead this is a transparent scoring + fair-assignment system:", { bold: true }), t(" every decision can be explained, every weight can be shown, nothing is a black box. That’s the right tool for this job, and something you can confidently defend to faculty.")]),

      H1("7. Want to change what matters most?"),
      P("The five weights in Section 3 are just settings. If the team decides that, say, industry background should matter more and hobbies less, we change two numbers and re-run — the whole matching updates in seconds. Nothing else needs rebuilding."),

      new Paragraph({ spacing: { before: 240, after: 80 }, children: [t("In one sentence", { bold: true, size: 24, color: NAVY })] }),
      callout([P([t("We pair mentors to be a complementary team, score how well each mentee fits each team across five factors (with AI reading the text by meaning), then place everyone in the arrangement that’s fairest and best overall — and we can explain every choice.", { bold: true, italics: true })], { spacing: { after: 0 } })], GREY, NAVY),
    ],
  }],
});

Packer.toBuffer(doc).then((buf) => {
  fs.mkdirSync("output", { recursive: true });
  fs.writeFileSync("output/Mentor_Mentee_Matching_Logic.docx", buf);
  console.log("Saved output/Mentor_Mentee_Matching_Logic.docx");
});
