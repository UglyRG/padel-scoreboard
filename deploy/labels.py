"""Generate and decode-check the private print sheet offline on the Mac."""
import argparse
from getpass import getpass
from io import BytesIO
import os
from pathlib import Path
import sys
import tempfile

import pypdfium2 as pdfium
from reportlab.graphics.barcode import qrencoder
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
import zxingcpp

URL = "http://10.42.0.1:8080"
SSID = "PADEL-SCORE"
INK = "#10283C"
BLUE = "#005BAD"
ORANGE = "#B03D09"


def wifi(password):
    if not (8 <= len(password) <= 63 and password.isascii() and password.isprintable()):
        raise SystemExit("Use the configured 8–63 printable ASCII characters.")
    escaped = "".join(("\\" if ch in '\\;,:"' else "") + ch for ch in password)
    return f"WIFI:T:WPA;S:{SSID};P:{escaped};;"


def draw_code(c, value, x, y, size):
    qr = qrencoder.QRCode(None, qrencoder.QRErrorCorrectLevel.Q)
    qr.addData(value)
    qr.make()
    step = size / (qr.moduleCount + 8)
    c.saveState()
    c.translate(x + step * 4, y + size - step * 4)
    c.scale(step, -step)
    c.setFillColorRGB(0, 0, 0)
    path = c.beginPath()
    for row, cells in enumerate(qr.modules):
        for col, dark in enumerate(cells):
            if dark:
                path.rect(col, row, 1, 1)
    c.drawPath(path, fill=1, stroke=0)
    c.restoreState()


def sheet(first, preview):
    buf = BytesIO()
    c = Canvas(buf, pagesize=A4)
    c.setTitle("Padel • Court labels")
    def text(x, y, label, size, color=INK, bold=False):
        c.setFillColor(HexColor(color))
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawCentredString(x, y, label)

    mid = A4[0] / 2
    text(mid, 274*mm, "SAMPLE ONLY   /   TEST WI-FI" if preview else "PADEL   /   COURT ACCESS", 17, bold=True)
    text(mid, 265*mm, "Print at 100% on A4. Cut out one pair. Keep the spare pair private.", 10)
    for top, width, height, size in [(248, 70, 85, 52), (136, 50, 65, 36)]:
        text(mid, (top+4)*mm, f"{width} × {height} mm each", 9, bold=True)
        for i, (title, name, value, color) in enumerate([
                ("1   Join Wi-Fi", SSID, first, BLUE),
                ("2   Open scoreboard", URL, URL, ORANGE)]):
            x = mid + (i - 0.5) * (width + 6) * mm
            y = (top-height)*mm
            c.setStrokeColor(HexColor("#91A2AC"))
            c.setLineWidth(0.5)
            c.rect(x-width*mm/2, y, width*mm, height*mm)
            text(x, (top-9)*mm, title, 14 if width==70 else 11, color, True)
            draw_code(c, value, x-size*mm/2, y+(height-size)*mm/2, size*mm)
            text(x, y+7*mm, name, 11 if width==70 else 9, bold=True)
    text(mid, 50*mm, "Stay connected when the phone reports no internet.", 11, bold=True)
    text(mid, 42*mm, "The first code grants Wi-Fi access. Scoring requires a separate operator login.", 10)
    c.setStrokeColor(HexColor(INK))
    c.line(mid-25*mm, 27*mm, mid+25*mm, 27*mm)
    text(mid, 21*mm, "50 mm scale check", 8)
    c.showPage()
    c.save()
    return buf.getvalue()


def verify(data, first):
    with pdfium.PdfDocument(data) as doc:
        page = doc[0]
        for dpi in (150, 300):
            bitmap = page.render(scale=dpi/72)
            img = bitmap.to_pil()
            for top, bottom in [(48, 134), (160, 227)]:
                for side, expected in enumerate((first, URL)):
                    half = img.width // 2
                    crop = img.crop((side*half, int(top*dpi/25.4), (side+1)*half,
                                     int(bottom*dpi/25.4)))
                    code = zxingcpp.read_barcode(crop, text_mode=zxingcpp.TextMode.Plain)
                    if not code or code.bytes != expected.encode():
                        raise SystemExit("Scan check failed. No file written.")
            bitmap.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", action="store_true")
    args = parser.parse_args()
    if args.sample:
        password = 'Synthetic;,:\\"test!'
    else:
        if not sys.stdin.isatty():
            raise SystemExit("Use a private Terminal.")
        password = getpass("Current PADEL-SCORE Wi-Fi password (hidden): ")
        if password != getpass("Repeat Wi-Fi password: "):
            raise SystemExit("Mismatch. No file written.")
    first = wifi(password)
    data = sheet(first, args.sample)
    verify(data, first)
    folder = Path(__file__).resolve().parent.parent / ".local" / "labels"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = folder / ("sample.pdf" if args.sample else "court-labels.pdf")
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
        f.write(data)
    os.replace(f.name, target)
    print("Both sizes decoded correctly at 150 and 300 dpi.")
    print(target)


if __name__ == "__main__":
    main()
