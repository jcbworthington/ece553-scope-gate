"""First-draft proposal slides for the ECE 553 scope-decision project."""

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

NAVY = RGBColor(0x1B, 0x3A, 0x4B)
TEAL = RGBColor(0x1F, 0x6F, 0x6A)
INK = RGBColor(0x1F, 0x29, 0x33)
MUTED = RGBColor(0x5C, 0x6B, 0x73)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PAPER = RGBColor(0xF4, 0xF7, 0xF8)
LINE = RGBColor(0xD5, 0xDE, 0xE2)
SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)


def _run(paragraph, text, size, bold, color, font="Calibri"):
    run = paragraph.add_run()
    run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return run


def add_text(slide, l, t, w, h, lines, anchor=MSO_ANCHOR.TOP):
    shape = slide.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = shape.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    tf.paragraphs[0].alignment = PP_ALIGN.LEFT
    shape.text_frame.auto_size = None
    # Vertical anchor lives on the body pr.
    tf._txBody.bodyPr.set("anchor", {MSO_ANCHOR.TOP: "t", MSO_ANCHOR.MIDDLE: "ctr"}[anchor])
    first = True
    for line in lines:
        paragraph = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        paragraph.alignment = line.get("align", PP_ALIGN.LEFT)
        paragraph.space_before = Pt(line.get("before", 0))
        paragraph.space_after = Pt(line.get("after", 0))
        _run(
            paragraph,
            line["text"],
            line.get("size", 16),
            line.get("bold", False),
            line.get("color", INK),
        )
    return shape


def add_rect(slide, l, t, w, h, fill, line=None, rounded=True):
    kind = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(kind, Inches(l), Inches(t), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(1)
    if rounded:
        shape.adjustments[0] = 0.08
    return shape


def fill_shape(shape, lines, anchor="t", margin=0.12):
    tf = shape.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    tf.margin_left = Inches(margin)
    tf.margin_right = Inches(margin)
    tf.margin_top = Inches(0.1)
    tf.margin_bottom = Inches(0.08)
    tf._txBody.bodyPr.set("anchor", anchor)
    first = True
    for line in lines:
        paragraph = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        paragraph.alignment = line.get("align", PP_ALIGN.LEFT)
        paragraph.space_before = Pt(line.get("before", 0))
        paragraph.space_after = Pt(line.get("after", 0))
        _run(
            paragraph,
            line["text"],
            line.get("size", 13),
            line.get("bold", False),
            line.get("color", INK),
        )
    return shape


def footer(slide, page):
    add_rect(slide, 0, 7.22, 13.333, 0.28, NAVY, rounded=False)
    add_text(
        slide,
        0.4,
        7.24,
        10,
        0.24,
        [{"text": "ECE 553  ·  Final project proposal  ·  Draft", "size": 11, "color": WHITE}],
        anchor=MSO_ANCHOR.MIDDLE,
    )
    add_text(
        slide,
        11.4,
        7.24,
        1.5,
        0.24,
        [{"text": f"{page}  /  3", "size": 11, "color": WHITE, "align": PP_ALIGN.RIGHT}],
        anchor=MSO_ANCHOR.MIDDLE,
    )


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def build():
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    prs.core_properties.title = "ECE 553 Final Project Proposal"
    prs.core_properties.subject = "Deciding whether a client change belongs in the current project"
    blank = prs.slide_layouts[6]

    # Slide 1 — use case
    s1 = prs.slides.add_slide(blank)
    add_rect(s1, 0, 0, 13.333, 0.12, TEAL, rounded=False)
    add_text(
        s1,
        0.45,
        0.32,
        12.4,
        0.85,
        [{"text": "Does this request belong in the current project?", "size": 32, "bold": True, "color": NAVY}],
    )
    add_text(
        s1,
        0.45,
        1.25,
        12.4,
        0.95,
        [
            {
                "text": "A client who does not write code asks for changes in ordinary sentences. The team has to say whether the request is still the original need, or work that should wait until after delivery.",
                "size": 18,
                "color": INK,
            }
        ],
    )

    left = add_rect(s1, 0.45, 2.4, 6.05, 4.5, PAPER, LINE)
    fill_shape(
        left,
        [
            {"text": "What a wrong call costs", "size": 18, "bold": True, "color": NAVY, "after": 10},
            {"text": "A wrong yes", "size": 16, "bold": True, "color": TEAL, "before": 6},
            {
                "text": "The team builds something the agreement did not include. The work is unpaid, and the completion date slips.",
                "size": 15,
                "color": INK,
                "after": 8,
            },
            {"text": "A wrong no", "size": 16, "bold": True, "color": TEAL, "before": 8},
            {
                "text": "The client is turned down on something they already asked for, and the answer does not point back to that agreement.",
                "size": 15,
                "color": INK,
            },
        ],
    )

    right = add_rect(s1, 6.75, 2.4, 6.1, 4.5, WHITE, LINE)
    fill_shape(
        right,
        [
            {"text": "Demo project: equipment checkout", "size": 18, "bold": True, "color": NAVY, "after": 6},
            {
                "text": "Original need: students reserve equipment, staff check it out, and the system sends a reminder.",
                "size": 15,
                "color": INK,
                "after": 10,
            },
            {"text": "“Put the item name in the reminder.”", "size": 15, "bold": True, "color": INK, "before": 4},
            {"text": "Same need. It can stay in this project.", "size": 14, "color": MUTED, "after": 6},
            {"text": "“Add a wish list.”", "size": 15, "bold": True, "color": INK},
            {"text": "New feature. Schedule it after delivery.", "size": 14, "color": MUTED, "after": 6},
            {"text": "“Sell the equipment instead of lending it.”", "size": 15, "bold": True, "color": INK},
            {"text": "The need itself changed. Agree again before building.", "size": 14, "color": MUTED},
        ],
    )
    footer(s1, 1)
    notes(
        s1,
        "About three minutes. The situation is a real kind of fixed-scope delivery. "
        "The checkout project is a realistic engagement we will write and label, not a live client. "
        "Say the client never cites a requirement number. They send a sentence.",
    )

    # Slide 2 — flow
    s2 = prs.slides.add_slide(blank)
    add_rect(s2, 0, 0, 13.333, 0.12, TEAL, rounded=False)
    add_text(
        s2,
        0.45,
        0.28,
        12.4,
        0.55,
        [{"text": "How one request moves through the system", "size": 30, "bold": True, "color": NAVY}],
    )
    add_text(
        s2,
        0.45,
        0.9,
        12.4,
        0.4,
        [
            {
                "text": "The client picks a project the team already defined. The model reads that record. A person makes the decision the client sees.",
                "size": 16,
                "color": INK,
            }
        ],
    )

    steps = [
        ("1", "Client", "Selects a project. Sends text, a text file, or both."),
        ("2", "App Service", "Loads the need, the requirements, the date, and past decisions."),
        ("3", "Azure OpenAI", "Returns a draft judgment. The prompt stays on the server."),
        ("4", "Developer", "Accepts the draft or chooses a different outcome."),
        ("5", "Client", "Sees that decision in plain language."),
    ]
    box_w = 2.22
    gap = 0.28
    left0 = 0.45
    top = 1.5
    height = 2.15
    for i, (num, title, body) in enumerate(steps):
        x = left0 + i * (box_w + gap)
        card = add_rect(s2, x, top, box_w, height, PAPER if i % 2 == 0 else WHITE, LINE)
        fill_shape(
            card,
            [
                {"text": num, "size": 12, "bold": True, "color": TEAL, "after": 2},
                {"text": title, "size": 16, "bold": True, "color": NAVY, "after": 4},
                {"text": body, "size": 13, "color": INK},
            ],
            margin=0.1,
        )
        if i < len(steps) - 1:
            add_text(
                s2,
                x + box_w - 0.02,
                top + 0.85,
                gap + 0.04,
                0.4,
                [{"text": "›", "size": 20, "bold": True, "color": TEAL, "align": PP_ALIGN.CENTER}],
            )

    record = add_rect(s2, 0.45, 3.9, 6.15, 2.95, WHITE, LINE)
    fill_shape(
        record,
        [
            {"text": "The project record", "size": 18, "bold": True, "color": NAVY, "after": 6},
            {
                "text": "Original need, numbered requirements, due date, buffer days, and a log of earlier decisions.",
                "size": 15,
                "color": INK,
                "after": 6,
            },
            {
                "text": "The model reads this object. It does not read the source code. The client can check a sentence. The client cannot check a file path.",
                "size": 15,
                "color": INK,
            },
        ],
    )
    store = add_rect(s2, 6.85, 3.9, 6.0, 2.95, WHITE, LINE)
    fill_shape(
        store,
        [
            {"text": "Azure Blob Storage", "size": 18, "bold": True, "color": NAVY, "after": 6},
            {
                "text": "The working copy keeps every request and decision after the browser is closed.",
                "size": 15,
                "color": INK,
                "after": 6,
            },
            {
                "text": "Reset, on the developer page, copies the seed shipped with the app back over that copy. The demo can start over.",
                "size": 15,
                "color": INK,
            },
        ],
    )
    footer(s2, 2)
    notes(
        s2,
        "About four minutes. Walk left to right. The attachment is part of the request and does not replace the stored need. "
        "An override replaces the draft: the client never sees the model’s first answer after a person has decided. "
        "Name the two Azure services: OpenAI for the judgment, Blob Storage for the record.",
    )

    # Slide 3 — outcomes and score
    s3 = prs.slides.add_slide(blank)
    add_rect(s3, 0, 0, 13.333, 0.12, TEAL, rounded=False)
    add_text(
        s3,
        0.45,
        0.26,
        12.4,
        0.5,
        [{"text": "Four outcomes, and two ways to score them", "size": 30, "bold": True, "color": NAVY}],
    )
    add_text(
        s3,
        0.45,
        0.84,
        12.4,
        0.4,
        [
            {
                "text": "The model chooses an outcome and a complexity band. A rule on the project decides whether the date moves.",
                "size": 16,
                "color": INK,
            }
        ],
    )

    rows = [
        ("Same need, date holds", "We can do this in the current project."),
        ("Same need, date moves", "This still matches what you asked for, and it would move the completion date."),
        ("New feature", "We can schedule this after the current project is finished."),
        ("Need changed", "This changes what the project is for. We should agree on the new need first."),
    ]
    y = 1.38
    for outcome, hears in rows:
        band = add_rect(s3, 0.45, y, 4.15, 0.78, TEAL)
        fill_shape(
            band,
            [{"text": outcome, "size": 15, "bold": True, "color": WHITE}],
            anchor="ctr",
            margin=0.12,
        )
        detail = add_rect(s3, 4.72, y, 8.15, 0.78, PAPER, LINE)
        fill_shape(
            detail,
            [{"text": hears, "size": 15, "color": INK}],
            anchor="ctr",
            margin=0.14,
        )
        y += 0.88

    rule = add_rect(s3, 0.45, 5.0, 6.15, 2.0, WHITE, LINE)
    fill_shape(
        rule,
        [
            {"text": "The date rule", "size": 16, "bold": True, "color": NAVY, "after": 4},
            {
                "text": "Complexity is low, medium, or high. The date moves when the band is high, or medium and the buffer is already small.",
                "size": 14,
                "color": INK,
            },
            {
                "text": "The model gives the band and the reason. It does not invent a new calendar date.",
                "size": 14,
                "color": INK,
                "before": 4,
            },
        ],
    )
    score = add_rect(s3, 6.85, 5.0, 6.0, 2.0, WHITE, LINE)
    fill_shape(
        score,
        [
            {"text": "What we will measure", "size": 16, "bold": True, "color": NAVY, "after": 4},
            {
                "text": "On requests labeled before the first call: did the outcome match the label, and did every quote come from that project object?",
                "size": 14,
                "color": INK,
            },
            {
                "text": "The same sentence is tried on two projects, so the selected record has to change the answer.",
                "size": 14,
                "color": INK,
                "before": 4,
            },
        ],
    )
    footer(s3, 3)
    notes(
        s3,
        "About three minutes. There are no results yet. The proposal commits to the two scores and to the date rule. "
        "High complexity is a new role, a payment, a new integration, or a change to the original need. "
        "Low complexity is a detail a current requirement already implies.",
    )

    out = "proposal/ECE553_proposal_draft.pptx"
    prs.save(out)
    return out


if __name__ == "__main__":
    print(build())
