"""Convert 交付文档.md to a formatted PDF with embedded screenshots."""
import os
import re
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.units import mm, inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle,
    PageBreak, KeepTogether, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.pdfgen import canvas
from reportlab.lib.utils import open_and_read

# ─── paths ────────────────────────────────────────────────────────────
BASE = os.path.dirname(os.path.abspath(__file__))
SRC_MD = os.path.join(BASE, "交付文档.md")
OUT_PDF = os.path.join(BASE, "交付文档.pdf")
SCREENSHOT_DIR = os.path.join(BASE, "screenshots")

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(BASE)), "output")
OUT_FINAL = os.path.join(OUTPUT_DIR, "交付文档.pdf")

os.makedirs(OUTPUT_DIR, exist_ok=True)

# ─── screenshot map (order in MD) ─────────────────────────────────────
SCREENSHOTS = [
    ("图1：主页面与欢迎界面", "screenshot_main.png"),
    ("图2：数学作业批改结果（思维链分析）", "屏幕截图 2026-06-09 165246.png"),
    ("图3：英语作业批改结果", "屏幕截图 2026-06-09 165522.png"),
    ("图4：批改详情（错误标注 + 分层评语 + 修改建议）", "屏幕截图 2026-06-09 165533.png"),
]

# ─── color palette ────────────────────────────────────────────────────
C_PRIMARY   = "#4A6CF7"
C_DARK      = "#1a1a2e"
C_BODY      = "#2d2d2d"
C_LIGHT_BG  = "#f0f4ff"
C_TABLE_HDR = "#4A6CF7"
C_TABLE_ALT = "#f5f8ff"
C_SEP       = HexColor("#cccccc")

PAGE_W, PAGE_H = A4
LEFT_M = 20 * mm
RIGHT_M = 20 * mm
TOP_M = 20 * mm
BOT_M = 20 * mm
CONTENT_W = PAGE_W - LEFT_M - RIGHT_M

# ─── styles ───────────────────────────────────────────────────────────
styles = getSampleStyleSheet()

S_TITLE = ParagraphStyle(
    "DocTitle", parent=styles["Title"],
    fontName="Helvetica-Bold", fontSize=24, textColor=C_DARK,
    spaceAfter=6 * mm, alignment=TA_CENTER, leading=32,
)
S_META = ParagraphStyle(
    "DocMeta", parent=styles["Normal"],
    fontName="Helvetica", fontSize=10, textColor=HexColor("#666666"),
    spaceAfter=2 * mm, alignment=TA_CENTER, leading=14,
)
S_H1 = ParagraphStyle(
    "SectionH1", parent=styles["Heading1"],
    fontName="Helvetica-Bold", fontSize=18, textColor=C_PRIMARY,
    spaceBefore=10 * mm, spaceAfter=6 * mm, leading=24,
)
S_H2 = ParagraphStyle(
    "SectionH2", parent=styles["Heading2"],
    fontName="Helvetica-Bold", fontSize=14, textColor=C_PRIMARY,
    spaceBefore=8 * mm, spaceAfter=4 * mm, leading=18,
)
S_H3 = ParagraphStyle(
    "SectionH3", parent=styles["Heading3"],
    fontName="Helvetica-Bold", fontSize=12, textColor=HexColor("#334488"),
    spaceBefore=6 * mm, spaceAfter=3 * mm, leading=15,
)
S_BODY = ParagraphStyle(
    "BodyCN", parent=styles["Normal"],
    fontName="SimSun-GB", fontSize=10.5, textColor=C_BODY,
    spaceAfter=4 * mm, leading=16, alignment=TA_JUSTIFY,
)
S_List = ParagraphStyle(
    "ListCN", parent=S_BODY, leftIndent=14 * mm, spaceAfter=2 * mm,
)
S_Code = ParagraphStyle(
    "CodeCN", parent=S_BODY,
    fontName="Courier", fontSize=9, textColor=HexColor("#333333"),
    backColor=HexColor("#f5f5f5"), borderWidth=1, borderPadding=4,
    spaceAfter=4 * mm, leading=13,
)
S_Caption = ParagraphStyle(
    "Caption", parent=S_BODY, fontSize=9, textColor=HexColor("#555555"),
    alignment=TA_CENTER, spaceAfter=8 * mm, leading=13,
)
S_Q = ParagraphStyle(
    "QBold", parent=S_BODY, fontName="Helvetica-Bold", fontSize=10.5,
    spaceAfter=1 * mm,
)
S_A = ParagraphStyle(
    "AFlat", parent=S_BODY, leftIndent=7 * mm, spaceAfter=6 * mm,
    leading=15,
)
S_PageNum = ParagraphStyle(
    "PageNum", parent=S_BODY, fontSize=8, textColor=HexColor("#999999"),
    alignment=TA_CENTER,
)

# ─── helper: safe paragraph text (escape < > &) ────────────────────────
def esc(text):
    """Escape HTML-special chars for reportlab Paragraph."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def para(text, style="S_BODY"):
    # Resolve style: if string, look up in module globals first, then styles dict
    if isinstance(style, str):
        resolved = globals().get(style)
        if resolved is None:
            resolved = styles.get(style)
        return Paragraph(esc(text), resolved or styles["Normal"])
    return Paragraph(esc(text), style)

# ─── parse md content ─────────────────────────────────────────────────
def parse_md(md_text):
    """Minimal MD parser → list of (type, content) tuples."""
    lines = md_text.splitlines()
    elements = []
    i = 0
    block_lines = []

    def flush_block():
        if not block_lines:
            return
        raw = "\n".join(block_lines)
        # code block
        if raw.startswith("```"):
            inner = "\n".join(raw.splitlines()[1:-1])
            elements.append(("code", inner))
        elif "---" in raw.strip():
            elements.append(("hr", ""))
        else:
            cleaned = _clean_md(raw)
            if cleaned.strip():
                elements.append(("p", cleaned))
        block_lines.clear()

    while i < len(lines):
        line = lines[i]

        # horizontal rule
        if re.match(r'^-{3,}$', line.strip()):
            flush_block()
            elements.append(("hr", ""))
            i += 1
            continue

        # heading
        m = re.match(r'^(#{1,3})\s+(.*)$', line)
        if m:
            flush_block()
            level = len(m.group(1))
            htext = re.sub(r'\**', '', m.group(2)).strip()
            elements.append(("h" + str(level), htext))
            i += 1
            continue

        # table
        if "|" in line and any("|" in lines[j] for j in range(i+1, min(i+5, len(lines)))):
            flush_block()
            rows = []
            while i < len(lines) and (lines[i].strip().startswith("|") or lines[i].strip() == ""):
                if lines[i].strip().startswith("|"):
                    cells = [c.strip() for c in lines[i].strip("| \t").split("|")]
                    rows.append(cells)
                i += 1
            if rows:
                elements.append(("table", rows))
            continue

        # blank line
        if not line.strip():
            i += 1
            continue

        block_lines.append(line)
        i += 1

    flush_block()
    return elements

def _clean_md(raw):
    """Strip markdown markup → plain HTML-like tags reportlab understands."""
    t = raw.strip()
    # bold
    t = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t)
    # italic
    t = re.sub(r'\*(.+?)\*', r'<i>\1</i>', t)
    # inline code
    t = re.sub(r'`(.+?)`', r'<font face="Courier"><small>\1</small></font>', t)
    # links → text only
    t = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'\1 (\2)', t)
    # blockquote
    t = re.sub(r'^&gt;\s?', '  &gt; ', t)
    return t

# ─── build flowables ──────────────────────────────────────────────────
def make_table(rows):
    """Create a reportlab Table from markdown-style rows."""
    if not rows:
        return None
    max_cols = max(len(r) for r in rows)
    data = []
    for row in rows:
        padded = row + [""] * (max_cols - len(row))
        data.append([Paragraph(esc(c), S_TableCell) for c in padded])
    return data, max_cols

S_TableCell = ParagraphStyle("TCell", parent=S_BODY, fontSize=9, leading=12, alignment=TA_LEFT)

def build_flowables(elements, img_paths):
    """Convert parsed elements into list of flowables."""
    story = []
    img_index = 0  # tracks screenshot images

    for etype, econtent in elements:
        if etype == "hr":
            story.append(Spacer(1, 4 * mm))
            story.append(HRFlowable(width="100%", thickness=1, color=C_SEP))
            story.append(Spacer(1, 4 * mm))
        elif etype.startswith("h"):
            level = int(etype[1])
            story.append(para(econtent, f"S_H{level}"))
        elif etype == "code":
            # render code as preformatted text blocks
            for cl in econtent.splitlines():
                story.append(Paragraph(f"<font face='Courier'><small>{esc(cl)}</small></font>", S_Code))
            story.append(Spacer(1, 2 * mm))
        elif etype == "table":
            rows = econtent
            max_cols = max(len(r) for r in rows) if rows else 0
            if max_cols == 0:
                continue
            cell_data = []
            for row in rows:
                padded = row + [""] * (max_cols - len(row))
                cell_data.append([Paragraph(esc(c), S_TableCell) for c in padded])
            t = Table(cell_data, colWidths=[CONTENT_W / max_cols] * max_cols)
            style_cmds = [
                ("BACKGROUND", (0, 0), (-1, 0), C_TABLE_HDR),
                ("TEXTCOLOR", (0, 0), (-1, 0), white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#d0d8f0")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
            for r_idx in range(1, len(cell_data)):
                if r_idx % 2 == 0:
                    style_cmds.append(("BACKGROUND", (0, r_idx), (-1, r_idx), C_TABLE_ALT))
            t.setStyle(style_cmds)
            story.append(t)
            story.append(Spacer(1, 3 * mm))
        elif etype == "p":
            # check if it's a screenshot caption
            if econtent.startswith("图"):
                # It's an image caption — try to embed the next screenshot
                if img_index < len(img_paths):
                    img_path = img_paths[img_index]
                    if os.path.exists(img_path):
                        try:
                            w = CONTENT_W * 0.85
                            h = w * 0.5625  # assume ~16:9 aspect ratio
                        except Exception:
                            w = CONTENT_W
                            h = 200 * mm
                        try:
                            img = Image(img_path, width=w, height=h)
                            story.append(img)
                        except Exception:
                            pass
                        img_index += 1
                    story.append(Spacer(1, 1 * mm))
                story.append(para(f"<b>{econtent}</b>", S_Caption))
            elif econtent.startswith("🔗"):
                story.append(para(econtent, S_Meta))
            elif econtent.startswith("> ") or econtent.startswith("✅") or econtent.startswith("📊") or econtent.startswith("🗺️") or econtent.startswith("💡") or econtent.startswith("🏆") or econtent.startswith("📈") or econtent.startswith("📖") or econtent.startswith("🌍") or econtent.startswith("🔢"):
                story.append(para(econtent, S_BODY))
            else:
                story.append(para(econtent, S_BODY))

    return story, img_index

# ─── page template ────────────────────────────────────────────────────
def page_template(canvas_obj, doc):
    canvas_obj.saveState()
    # header line
    canvas_obj.setStrokeColor(C_PRIMARY)
    canvas_obj.setLineWidth(0.5)
    canvas_obj.line(LEFT_M, PAGE_H - 12 * mm, PAGE_W - RIGHT_M, PAGE_H - 12 * mm)
    canvas_obj.setFont("Helvetica", 8)
    canvas_obj.setFillColor(HexColor("#999999"))
    canvas_obj.drawString(LEFT_M, PAGE_H - 15 * mm, "教师作业批改助手 — 产品交付文档")
    # footer
    canvas_obj.drawRightString(PAGE_W - RIGHT_M, 12 * mm, f"第 {doc.page} 页")
    canvas_obj.restoreState()


# ─── find Chinese font ───────────────────────────────────────────────
def find_chinese_font():
    """Try to find a usable Chinese font on Windows."""
    candidates = [
        ("SimSun", r"C:\Windows\Fonts\simsun.ttc"),
        ("MSYHei", r"C:\Windows\Fonts\msyh.ttc"),
        ("MicrosoftYaHei", r"C:\Windows\Fonts\msyh.ttc"),
        ("SimHei", r"C:\Windows\Fonts\simhei.ttf"),
        ("FangSong", r"C:\Windows\Fonts\fangsdi.ttf"),
        ("KaiTi", r"C:\Windows\Fonts\kaiti.ttf"),
    ]
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfbase import pdfmetrics
    for name, path in candidates:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont(name, path))
                print(f"Chinese font registered: {name} from {path}")
                return name
            except Exception as e:
                print(f"Failed to register {name}: {e}")
    return None


# ─── main ─────────────────────────────────────────────────────────────
with open(SRC_MD, "r", encoding="utf-8") as f:
    md_text = f.read()

elements = parse_md(md_text)

# resolve screenshot paths
img_paths = [os.path.join(SCREENSHOT_DIR, name) for _, name in SCREENSHOTS]

# Register Chinese font first
cn_font = find_chinese_font()
if cn_font:
    for _k, _v in list(globals().items()):
        if isinstance(_v, ParagraphStyle):
            _v.fontName = cn_font
            _v.wordWrap = "CJK-WMConfigurable"

story, used_imgs = build_flowables(elements, img_paths)

print(f"Parsed {len(elements)} elements, embedded {used_imgs}/{len(img_paths)} screenshots.")

# Build PDF
doc = SimpleDocTemplate(
    OUT_FINAL,
    pagesize=A4,
    leftMargin=LEFT_M, rightMargin=RIGHT_M,
    topMargin=TOP_M, bottomMargin=BOT_M,
    title="教师作业批改助手 — 产品交付文档",
    author="AI Agent Project",
)

doc.build(story)

# Verify
if os.path.exists(OUT_FINAL):
    size_kb = os.path.getsize(OUT_FINAL) / 1024
    print(f"PDF created successfully: {OUT_FINAL} ({size_kb:.0f} KB)")
else:
    print("ERROR: PDF was not created!")
