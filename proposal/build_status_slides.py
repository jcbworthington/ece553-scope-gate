"""Lec-12 project status slides. Same visual language as the proposal deck."""

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

NAVY = RGBColor(0x1B, 0x3A, 0x4B)
TEAL = RGBColor(0x1F, 0x6F, 0x6A)
INK = RGBColor(0x1F, 0x29, 0x33)
MUTED = RGBColor(0x5C, 0x6B, 0x73)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PAPER = RGBColor(0xF4, 0xF7, 0xF8)
LINE = RGBColor(0xD5, 0xDE, 0xE2)
SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"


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
            line.get("font", "Calibri"),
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
            line.get("font", "Calibri"),
        )
    return shape


def footer(slide, page, total=5):
    add_rect(slide, 0, 7.22, 13.333, 0.28, NAVY, rounded=False)
    add_text(
        slide,
        0.4,
        7.24,
        10.2,
        0.24,
        [{"text": "ECE 553  ·  Final project status  ·  Lec-12", "size": 11, "color": WHITE}],
        anchor=MSO_ANCHOR.MIDDLE,
    )
    add_text(
        slide,
        11.2,
        7.24,
        1.7,
        0.24,
        [{"text": f"{page}  /  {total}", "size": 11, "color": WHITE, "align": PP_ALIGN.RIGHT}],
        anchor=MSO_ANCHOR.MIDDLE,
    )


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def add_picture_fit(slide, path, l, t, w, h):
    """Place a picture in a box, keeping aspect ratio, aligned top-left."""
    from PIL import Image

    box_w = Inches(w)
    box_h = Inches(h)
    with Image.open(path) as image:
        pw, ph = image.size
    scale = min(box_w / pw, box_h / ph)
    pic_w = int(pw * scale)
    pic_h = int(ph * scale)
    return slide.shapes.add_picture(str(path), Inches(l), Inches(t), Emu(pic_w), Emu(pic_h))


def build():
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    prs.core_properties.title = "ECE 553 Final Project Status"
    prs.core_properties.subject = "Scope Gate: use case, architecture, data flow, and the model call"
    blank = prs.slide_layouts[6]

    # --- 1. Use case ---
    s1 = prs.slides.add_slide(blank)
    add_rect(s1, 0, 0, 13.333, 0.12, TEAL, rounded=False)
    add_text(
        s1,
        0.45,
        0.28,
        12.4,
        0.55,
        [{"text": "Does this request belong in the current project?", "size": 30, "bold": True, "color": NAVY}],
    )
    add_text(
        s1,
        0.45,
        0.88,
        12.4,
        0.7,
        [
            {
                "text": "A client who does not write code asks for project modifications in ordinary sentences. The team has to say whether the request is still the original need, or work that should wait until after delivery.",
                "size": 16,
                "color": INK,
            }
        ],
    )

    left = add_rect(s1, 0.45, 1.7, 4.7, 5.2, PAPER, LINE)
    fill_shape(
        left,
        [
            {"text": "What a wrong call costs", "size": 17, "bold": True, "color": NAVY, "after": 8},
            {"text": "A wrong yes", "size": 15, "bold": True, "color": TEAL, "before": 4},
            {
                "text": "The team builds something the original request did not include. That adds unneeded complexity and will likely move the completion date.",
                "size": 14,
                "color": INK,
                "after": 8,
            },
            {"text": "A wrong no", "size": 15, "bold": True, "color": TEAL, "before": 6},
            {
                "text": "The client is turned down on a requirement the project actually needs in order to remain functional.",
                "size": 14,
                "color": INK,
                "after": 10,
            },
            {"text": "Status", "size": 15, "bold": True, "color": TEAL, "before": 6},
            {
                "text": "The client and developer pages are live on Azure App Service. Five outcomes are in the product, including rejected and not clear.",
                "size": 14,
                "color": INK,
            },
        ],
    )

    categories = [
        ("In scope", "Modify current requirements.", "“The API schema is changing, can you update the code to meet the schema?”"),
        ("Change order", "Not in this project’s requirements.", "“Can you add a module so the system can translate languages?”"),
        ("Need changed", "The project itself would change.", "“Sell the equipment instead of lending it.”"),
        ("Rejected", "Does not belong in this product.", "“Can you make the grocery checkout system play Minecraft?”"),
        ("Not clear", "Too vague to compare to the record.", "“Make it more secure.”"),
    ]
    y = 1.7
    for title, blurb, example in categories:
        band = add_rect(s1, 5.4, y, 7.45, 0.96, WHITE, LINE)
        fill_shape(
            band,
            [
                {"text": f"{title}  ·  {blurb}", "size": 14, "bold": True, "color": NAVY, "after": 2},
                {"text": example, "size": 13, "color": MUTED},
            ],
            margin=0.12,
        )
        y += 1.04

    footer(s1, 1)
    notes(
        s1,
        "Use case. About two minutes. Keep these category names: in scope, change order, "
        "need changed, rejected, not clear. The live app maps those to same_need, new_feature, "
        "need_changed, rejected, and not_clear. The client never cites a requirement id. They send a sentence. "
        "If you split the talk, this is a good opening speaker.",
    )

    # --- 2. Architecture ---
    s2 = prs.slides.add_slide(blank)
    add_rect(s2, 0, 0, 13.333, 0.12, TEAL, rounded=False)
    add_text(
        s2,
        0.45,
        0.26,
        12.4,
        0.5,
        [{"text": "System architecture", "size": 30, "bold": True, "color": NAVY}],
    )
    add_text(
        s2,
        0.45,
        0.82,
        12.4,
        0.4,
        [
            {
                "text": "Two browsers, one Flask app on Azure, a working copy of the project folders, and the homework Azure OpenAI deployment.",
                "size": 16,
                "color": INK,
            }
        ],
    )

    browsers = [
        (0.45, "Client portal", "Pick a project. Read the README. Send a sentence or a text file. See the decision in plain language."),
        (6.9, "Developer portal", "See the draft, the quotes, and the date rule. Accept it, or record an override. Reset recopies the seed."),
    ]
    for x, title, body in browsers:
        card = add_rect(s2, x, 1.38, 5.95, 1.55, PAPER, LINE)
        fill_shape(
            card,
            [
                {"text": title, "size": 16, "bold": True, "color": NAVY, "after": 4},
                {"text": body, "size": 14, "color": INK},
            ],
        )

    hub = add_rect(s2, 2.35, 3.15, 8.6, 1.35, NAVY)
    fill_shape(
        hub,
        [
            {"text": "Azure App Service  ·  Flask  ·  gunicorn", "size": 18, "bold": True, "color": WHITE, "after": 4},
            {
                "text": "Python 3.12. Prompt, date rule, and pages stay on the server. No API key in the repo.",
                "size": 14,
                "color": WHITE,
            },
        ],
        anchor="ctr",
    )

    stores = [
        (0.45, "Azure Blob Storage", "Working README files, requests.json, and uploads. Same paths as the seed folders. Local disk is used when the connection string is unset."),
        (6.9, "Azure OpenAI", "Homework deployment ece553fall2026-gpt-6-luna-2026-09-22. One responses.create call per submit. The model never writes the due date."),
    ]
    for x, title, body in stores:
        card = add_rect(s2, x, 4.72, 5.95, 2.18, WHITE, LINE)
        fill_shape(
            card,
            [
                {"text": title, "size": 16, "bold": True, "color": NAVY, "after": 4},
                {"text": body, "size": 14, "color": INK},
            ],
        )

    footer(s2, 2)
    notes(
        s2,
        "Architecture. About two minutes. Name the two Azure services out loud: App Service hosts Flask; "
        "Blob Storage holds the working project folders; OpenAI is the homework deployment from the class notebooks. "
        "Do not show the API key or the connection string. Reset on the developer page recopies the packaged seeds.",
    )

    # --- 3. Data flow ---
    s3 = prs.slides.add_slide(blank)
    add_rect(s3, 0, 0, 13.333, 0.12, TEAL, rounded=False)
    add_text(
        s3,
        0.45,
        0.24,
        12.4,
        0.5,
        [{"text": "How one request moves through the system", "size": 28, "bold": True, "color": NAVY}],
    )
    add_text(
        s3,
        0.45,
        0.78,
        12.4,
        0.38,
        [
            {
                "text": "The client picks a project the team already defined. The model reads that folder. A person makes the decision the client sees.",
                "size": 16,
                "color": INK,
            }
        ],
    )

    steps = [
        ("1", "Client", "Selects a project, sees the README, and sends text, a text file, or both."),
        ("2", "App Service", "Loads that folder: need, requirements, due date, and the decision log."),
        ("3", "Azure OpenAI", "Returns a JSON draft. The prompt stays on the server."),
        ("4", "Developer", "Accepts the draft or chooses a different outcome."),
        ("5", "Client", "Sees the decision, and the new line on that project’s decision log."),
    ]
    box_w = 2.22
    gap = 0.28
    left0 = 0.45
    top = 1.28
    height = 2.2
    for i, (num, title, body) in enumerate(steps):
        x = left0 + i * (box_w + gap)
        card = add_rect(s3, x, top, box_w, height, PAPER if i % 2 == 0 else WHITE, LINE)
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
                s3,
                x + box_w - 0.02,
                top + 0.85,
                gap + 0.04,
                0.4,
                [{"text": "›", "size": 20, "bold": True, "color": TEAL, "align": PP_ALIGN.CENTER}],
            )

    record = add_rect(s3, 0.45, 3.7, 6.15, 3.2, WHITE, LINE)
    fill_shape(
        record,
        [
            {"text": "The project record", "size": 18, "bold": True, "color": NAVY, "after": 6},
            {
                "text": "Original need, requirements in progress, out of scope, due date, buffer, and a log of earlier decisions.",
                "size": 15,
                "color": INK,
                "after": 6,
            },
            {
                "text": "The prompt pastes that folder: README first, then the project files. Every quote has to appear in that paste.",
                "size": 15,
                "color": INK,
            },
        ],
    )
    store = add_rect(s3, 6.85, 3.7, 6.0, 3.2, WHITE, LINE)
    fill_shape(
        store,
        [
            {"text": "What gets written", "size": 18, "bold": True, "color": NAVY, "after": 6},
            {
                "text": "Accept appends one decision-log line on the working README. The client snapshot rereads that file.",
                "size": 15,
                "color": INK,
                "after": 6,
            },
            {
                "text": "The due date and requirement statuses are still the seed values. Moving those on Accept is the next write path.",
                "size": 15,
                "color": INK,
            },
        ],
    )
    footer(s3, 3)
    notes(
        s3,
        "Data flow. Walk left to right. The attachment is part of the request and does not replace the stored need. "
        "After Accept, the client sees a plain-language sentence and the decision log on the project snapshot. "
        "Be explicit: we do not yet rewrite the due date or mark a requirement done. An override replaces the draft, "
        "so the client never sees the model’s first answer after a person has decided.",
    )

    # --- 4. Tool-calling / model call ---
    s4 = prs.slides.add_slide(blank)
    add_rect(s4, 0, 0, 13.333, 0.12, TEAL, rounded=False)
    add_text(
        s4,
        0.45,
        0.24,
        12.4,
        0.48,
        [{"text": "The model call, then local tools", "size": 28, "bold": True, "color": NAVY}],
    )
    add_text(
        s4,
        0.45,
        0.76,
        12.4,
        0.4,
        [
            {
                "text": "One Azure OpenAI call per submit. Python functions then check the quotes and decide whether the date would move.",
                "size": 16,
                "color": INK,
            }
        ],
    )

    tools = [
        ("1  load_project", "Read the selected folder. Paste README.md first, then every other file."),
        ("2  responses.create", "Homework deployment. User message only. Reply must be JSON: outcome, complexity, quotes, reason."),
        ("3  parse_reply", "Every quote must be a substring of that paste. Invented dates are rejected. not_clear may have empty quotes."),
        ("4  affects_current_date", "Local rule. High always moves the date. Medium moves it when the buffer is already small. Only same_need can move it."),
    ]
    y = 1.28
    for title, body in tools:
        band = add_rect(s4, 0.45, y, 6.35, 1.28, PAPER if y < 4 else WHITE, LINE)
        fill_shape(
            band,
            [
                {"text": title, "size": 15, "bold": True, "color": NAVY, "after": 3},
                {"text": body, "size": 13, "color": INK},
            ],
            margin=0.12,
        )
        y += 1.38

    sample = add_rect(s4, 7.05, 1.28, 5.8, 3.55, NAVY)
    fill_shape(
        sample,
        [
            {"text": "Model JSON  ·  reminder item name", "size": 14, "bold": True, "color": WHITE, "after": 8},
            {
                "text": '{',
                "size": 14,
                "color": WHITE,
                "font": "Consolas",
            },
            {"text": '  "outcome": "same_need",', "size": 14, "color": WHITE, "font": "Consolas"},
            {"text": '  "complexity": "low",', "size": 14, "color": WHITE, "font": "Consolas"},
            {"text": '  "quotes": ["Students reserve",', "size": 14, "color": WHITE, "font": "Consolas"},
            {"text": '             "equipment..."],', "size": 14, "color": WHITE, "font": "Consolas"},
            {"text": '  "reason": "The reminder is', "size": 14, "color": WHITE, "font": "Consolas"},
            {"text": '             already required."', "size": 14, "color": WHITE, "font": "Consolas"},
            {"text": "}", "size": 14, "color": WHITE, "font": "Consolas"},
        ],
        margin=0.16,
    )
    after = add_rect(s4, 7.05, 5.02, 5.8, 1.88, WHITE, LINE)
    fill_shape(
        after,
        [
            {"text": "Code, not the model", "size": 16, "bold": True, "color": NAVY, "after": 4},
            {
                "text": "date_moved is computed from outcome and complexity. The client sentence is looked up from that flag. Accept writes the decision log.",
                "size": 14,
                "color": INK,
            },
        ],
    )
    footer(s4, 4)
    notes(
        s4,
        "Tool-calling / model demonstration. Lec-12 asks for this. Live path: client.responses.create on the homework "
        "deployment, then Python tools. It is not a Chat Completions tools= array. If they ask, say so, then show the "
        "developer page: outcome, quotes copied from the folder, and the date rule. Demo ideas: "
        "“Put the item name in the reminder email” → same_need; “play Minecraft” → rejected; “make it good” → not_clear "
        "with empty quotes. Do not paste the API key.",
    )

    # --- 5. Demo / remaining ---
    s5 = prs.slides.add_slide(blank)
    add_rect(s5, 0, 0, 13.333, 0.12, TEAL, rounded=False)
    add_text(
        s5,
        0.45,
        0.22,
        12.4,
        0.42,
        [{"text": "What we can show, and what is next", "size": 28, "bold": True, "color": NAVY}],
    )

    client_shot = ASSETS / "client-readme.png"
    developer_shot = ASSETS / "developer-draft.png"
    add_rect(s5, 0.4, 0.78, 6.2, 4.55, WHITE, LINE, rounded=False)
    add_picture_fit(s5, client_shot, 0.48, 0.86, 6.04, 4.38)
    add_text(
        s5,
        0.45,
        5.35,
        6.15,
        0.28,
        [{"text": "Client  ·  working README for the selected project", "size": 12, "bold": True, "color": MUTED}],
    )

    add_rect(s5, 6.75, 0.78, 6.15, 4.55, WHITE, LINE, rounded=False)
    add_picture_fit(s5, developer_shot, 6.83, 0.86, 5.99, 4.38)
    add_text(
        s5,
        6.75,
        5.35,
        6.15,
        0.28,
        [{"text": "Developer  ·  draft from the model call", "size": 12, "bold": True, "color": MUTED}],
    )

    live = add_rect(s5, 0.45, 5.68, 6.15, 1.28, PAPER, LINE)
    fill_shape(
        live,
        [
            {"text": "Live now", "size": 14, "bold": True, "color": NAVY, "after": 2},
            {
                "text": "Five outcomes. README snapshot. Accept, override, and reset. Decision log updates after Accept.",
                "size": 13,
                "color": INK,
            },
        ],
        margin=0.1,
    )
    nxt = add_rect(s5, 6.75, 5.68, 6.1, 1.28, WHITE, LINE)
    fill_shape(
        nxt,
        [
            {"text": "Next", "size": 14, "bold": True, "color": NAVY, "after": 2},
            {
                "text": "Rewrite due date and requirement status when a request is fully processed. Score labeled requests against the model.",
                "size": 13,
                "color": INK,
            },
        ],
        margin=0.1,
    )
    footer(s5, 5)
    notes(
        s5,
        "Demo. Prefer the live Azure site if it is up. Flow: pick Equipment checkout, point at progress and the due date, "
        "submit a sentence, switch to developer, show quotes and Accept. Then show the decision log on the client snapshot. "
        "If the site is slow after deploy, use these screenshots. Remaining work: Accept does not yet move the printed due date "
        "or mark a requirement done. labels.json is written; a scored run still needs the homework key. "
        "Homework: every teammate uploads this same file to Canvas.",
    )

    out = HERE / "ECE553_status_draft.pptx"
    prs.save(out)
    return out


if __name__ == "__main__":
    print(build())
