"""Render the same project snapshot as the analytics page."""
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas


def build_pdf(project, data):
    output = BytesIO()
    page = Canvas(output, pagesize=A4)
    page.setTitle("Task monitoring report")
    navy, gray, green, red = "#18314a", "#47647d", "#10877d", "#db6246"

    def label(x, y, text, size=10, bold=False, color=navy, limit=500):
        font = "Helvetica-Bold" if bold else "Helvetica"
        page.setFont(font, size)
        page.setFillColor(color)
        text = " ".join(str(text).split())
        if page.stringWidth(text, font, size) > limit:
            while text and page.stringWidth(text+"...", font, size) > limit:
                text = text[:-1]
            text += "..."
        page.drawString(x, y, text)

    def header():
        label(42, 792, "MONITORING   /   PROJECT REPORT", 10, True, green)
        label(42, 756, "Sample data | Task analytics" if data["sample"] else project.name or "Task analytics", 24, True)
        label(42, 734, data["period"], 11, color=gray)
        label(42, 50, "Based on retained completion pings only. Missed deadlines without a ping are excluded.", 9, color=gray)
        label(42, 35, "Slow runs require five prior timed successes in the selected period.", 9, color=gray)
        label(525, 35, str(page.getPageNumber()))

    def line(y, cells, bold=False):
        for x, value in zip([42, 235, 299, 355, 425, 513], cells):
            label(x, y, value, 9, bold, limit=182 if x == 42 else 82)

    def columns(y):
        line(y, ["CHECK", "OK", "FAILED", "RATE", "MEDIAN", "SLOW"], True)
        return y - 26

    header()
    for i, (title, key) in enumerate([("Success rate","rate"), ("Successful","ok"),
                                       ("Failed","failed"), ("Slow successes","slow")]):
        label(42+130*i, 688, title, color=gray)
        label(42+130*i, 660, data[key], 20, True)
    label(42, 610, "Daily completions", 15, True)
    label(376, 610, "Successful", 10, True, green)
    label(463, 610, "Failed", 10, True, red)
    width = 510 / data["days"]
    for i, bar in enumerate(data["bars"]):
        y = 460
        for key, color in [("h", green), ("f", red)]:
            page.setFillColor(color)
            if not bar[key]:
                continue
            page.rect(42+i*width, y, width-4, bar[key], fill=1, stroke=0)
            y += bar[key]
        count = bar["ok"] + bar["failed"]
        if count:
            label(42+i*width, y+3, count, 8, limit=width-1)
    page.setStrokeColor("#cbd6df")
    page.line(42,459,552,459)
    label(42,442,data["bars"][0]["day"],9,color=gray)
    label(500,442,data["bars"][-1]["day"],9,color=gray)
    label(42,400,"Performance by check",15,True)
    y = columns(373)
    if not data["rows"]:
        label(42,y,"No checks in this project.")
    for row in data["rows"]:
        if y < 100:
            page.showPage()
            header()
            y = columns(692)
        line(y,[row[k] for k in ("name","ok","failed","rate","duration","slow")])
        if row.get("latest"):
            y -= 15
            label(42,y,"Latest slow run: "+row["latest"],9,color=gray)
        y -= 25
    page.save()
    return output.getvalue()
