import json
import textwrap
from io import BytesIO
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4


from pathlib import Path
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

font = TTFont("Studio", str(Path(__file__).parent / "fonts" / "DejaVuSans.ttf"))
pdfmetrics.registerFont(font)


def printable(text):
    # Unsupported glyphs remain recoverable instead of becoming blank squares.
    return "".join(
        ch if ord(ch) in font.face.charToGlyph else ch.encode("unicode_escape").decode()
        for ch in str(text)
    )


def pdf(report):
    buf = BytesIO()
    canvas = Canvas(buf, pagesize=A4)
    canvas.setTitle("ML Audit Studio | " + report["workspace"])
    canvas.setFillColorRGB(0.09, 0.14, 0.25)
    canvas.rect(0, 637, 596, 205, fill=1, stroke=0)
    canvas.setFillColorRGB(0.66, 0.75, 1)
    canvas.setFont("Studio", 11)
    canvas.drawString(
        36,
        793,
        "ML AUDIT STUDIO     /     "
        + ("SYNTHETIC EXAMPLE" if report["demo"] else "PRIVATE DATASET"),
    )
    canvas.setFillColorRGB(1, 1, 1)
    canvas.setFont("Studio", 26)
    canvas.drawString(36, 738, "Audit findings")
    canvas.setFont("Studio", 13)
    canvas.drawString(36, 707, printable(report["workspace"])[:55])
    canvas.setFont("Studio", 10)
    canvas.drawString(
        36,
        677,
        report["timestamp"]
        + "    /    "
        + report["config"]["task"].upper()
        + "    /    "
        + str(report["inputs"]["current"]["rows"])
        + " rows",
    )
    findings = report["findings"]
    issues = [f for f in findings if f["status"] == "issue detected"]
    for i, (name, status) in enumerate(
        [
            ("Issues", "issue detected"),
            ("No issue detected", "no issue detected"),
            ("Inconclusive", "inconclusive"),
            ("Not tested", "not tested"),
        ]
    ):
        x = 36 + 132 * i
        canvas.setFillColorRGB(0.95, 0.96, 0.99)
        canvas.roundRect(x, 530, 121, 75, 9, fill=1, stroke=0)
        canvas.setFillColorRGB(0.15, 0.21, 0.35)
        canvas.setFont("Studio", 10)
        canvas.drawString(x + 12, 581, name)
        canvas.setFont("Studio", 20)
        canvas.drawString(
            x + 12, 548, str(sum(f["status"] == status for f in findings))
        )
    canvas.setFont("Studio", 15)
    canvas.drawString(
        36,
        490,
        "Investigations" if issues else "No issues flagged by the selected checks",
    )
    for i, f in enumerate(issues[:8]):
        canvas.setFont("Studio", 10)
        canvas.drawString(
            36,
            461 - 44 * i,
            printable(f["id"] + "   /   " + f["title"])[:76],
        )
        canvas.setFont("Studio", 10)
        canvas.drawString(36, 446 - 44 * i, printable(f["next_step"])[:80])
    canvas.setFont("Studio", 10)
    canvas.drawString(
        36,
        85,
        "See the evidence pages for every check, measured result, threshold and limitation.",
    )
    canvas.drawString(
        36,
        68,
        "These screens support investigation. Results provide no guarantee or certification.",
    )
    canvas.showPage()
    y = 0

    def line(text, bold=False):
        nonlocal y
        safe = printable(text)
        for part in textwrap.wrap(safe, 51 if bold else 78):
            if y < 60:
                if y:
                    canvas.showPage()
                canvas.setFillColorRGB(0.12, 0.18, 0.33)
                canvas.rect(0, 779, 596, 63, fill=1, stroke=0)
                canvas.setFillColorRGB(1, 1, 1)
                canvas.setFont("Studio", 14)
                canvas.drawString(36, 805, "ML Audit Studio   /   Evidence report")
                canvas.setFont("Studio", 10)
                canvas.drawRightString(
                    554,
                    805,
                    ("SYNTHETIC" if report["demo"] else "PRIVATE")
                    + "   |   "
                    + str(canvas.getPageNumber()),
                )
                y = 752
            canvas.setFillColorRGB(
                0.14, 0.26, 0.68
            ) if bold else canvas.setFillColorRGB(0.13, 0.18, 0.26)
            canvas.setFont("Studio", 11 if bold else 9)
            canvas.drawString(36, y, part)
            y -= 16 if bold else 12

    line(report["workspace"] + "   /   " + report["timestamp"], True)
    for k in [
        "id",
        "inputs",
        "config",
        "features",
        "versions",
        "resources",
        "definitions",
    ]:
        if k not in report:
            continue
        line(k.upper(), True)
        if isinstance(report[k], dict):
            for name, value in report[k].items():
                line(
                    name
                    + "  /  "
                    + (
                        value
                        if isinstance(value, str)
                        else json.dumps(value, ensure_ascii=False, sort_keys=True)
                    )
                )
        else:
            line(json.dumps(report[k], ensure_ascii=False, sort_keys=True))
    for f in report["findings"]:
        y = 1 if y < 150 else y - 8
        line(f["id"] + "  /  " + f["title"] + "  /  " + f["status"].upper(), True)
        for k in ("n", "evidence", "reference", "method", "limitations", "next_step"):
            label = {"n": "Sample size", "next_step": "Next investigation"}.get(
                k, k.title()
            )
            line(
                label
                + "  /  "
                + (
                    f[k]
                    if isinstance(f[k], str)
                    else json.dumps(f[k], ensure_ascii=False, sort_keys=True)
                )
            )
    line("See JSON for chart data. Private exports omit row examples by default.", True)
    canvas.save()
    return buf.getvalue()
