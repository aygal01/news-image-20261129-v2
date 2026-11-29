#!/usr/bin/env python3
"""Draw a one-page newspaper front page summing up the world news of
Sunday 29 November 2026, and write it as a PNG to /output/entry.png.

Pure Python 3.13 standard library: no third-party packages, no network,
no files read at runtime. Every story is baked into this file as data.
The output is deterministic: two runs write byte-identical files.

Layout (1024 x 1024):
  masthead, one lead story, two feature stories, six cards, and a dense
  "day in brief" column of 44 one-line briefs. 53 stories in total.
"""

import os
import struct
import zlib

WIDTH = 1024
HEIGHT = 1024

# ---------------------------------------------------------------------------
# Palette: a classic broadsheet look, ink on newsprint.
# ---------------------------------------------------------------------------
PAPER = (250, 246, 236)
INK = (18, 18, 20)
RED = (178, 34, 28)
BLUE = (28, 62, 120)
GREY = (110, 108, 100)
LIGHT = (232, 226, 212)
MIDGREY = (200, 195, 180)
WHITE = (255, 255, 255)
GOLD = (176, 132, 40)

# ---------------------------------------------------------------------------
# PNG encoder (stdlib only): 8-bit RGB, no interlace, filter 0 per row.
# ---------------------------------------------------------------------------


def encode_png(rgb, width, height):
    """Encode a flat RGB bytearray as a PNG file's bytes."""
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    compressed = zlib.compress(bytes(raw), 6)

    def chunk(kind, payload):
        out = struct.pack(">I", len(payload)) + kind + payload
        out += struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
        return out

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", compressed)
        + chunk(b"IEND", b"")
    )


# ---------------------------------------------------------------------------
# Canvas: a mutable RGB buffer with rectangle, line and text primitives.
# ---------------------------------------------------------------------------


class Canvas:
    def __init__(self, width, height, background):
        self.width = width
        self.height = height
        self.pixels = bytearray(background) * (width * height)

    def set_pixel(self, x, y, color):
        if 0 <= x < self.width and 0 <= y < self.height:
            i = (y * self.width + x) * 3
            self.pixels[i:i + 3] = bytes(color)

    def fill_rect(self, x, y, w, h, color):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.width, x + w)
        y1 = min(self.height, y + h)
        row = bytes(color) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.width + x0) * 3
            self.pixels[i:i + len(row)] = row

    def rect(self, x, y, w, h, color, thickness=1):
        self.fill_rect(x, y, w, thickness, color)
        self.fill_rect(x, y + h - thickness, w, thickness, color)
        self.fill_rect(x, y, thickness, h, color)
        self.fill_rect(x + w - thickness, y, thickness, h, color)

    def hline(self, x, y, w, color, thickness=1):
        self.fill_rect(x, y, w, thickness, color)

    def vline(self, x, y, h, color, thickness=1):
        self.fill_rect(x, y, thickness, h, color)

    def line(self, x0, y0, x1, y1, color):
        """Bresenham line, for simple drawn decorations."""
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = x0, y0
        while True:
            self.set_pixel(x, y, color)
            if x == x1 and y == y1:
                return
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def circle(self, cx, cy, r, color):
        """Midpoint circle outline."""
        x = 0
        y = r
        d = 1 - r
        while x <= y:
            for px, py in (
                (cx + x, cy + y), (cx - x, cy + y),
                (cx + x, cy - y), (cx - x, cy - y),
                (cx + y, cy + x), (cx - y, cy + x),
                (cx + y, cy - x), (cx - y, cy - x),
            ):
                self.set_pixel(px, py, color)
            if d < 0:
                d += 2 * x + 3
            else:
                d += 2 * (x - y) + 5
                y -= 1
            x += 1


# ---------------------------------------------------------------------------
# Bitmap font: hand-drawn 5x7 glyphs, one row string per scanline.
# Only capitals, digits and punctuation are needed: every string drawn
# through this font is upper-cased first, broadsheet style.
# ---------------------------------------------------------------------------

FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
}

FONT.update({
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ";": ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '"': ("01010", "01010", "01010", "00000", "00000", "00000", "00000"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "&": ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    "+": ("00000", "00100", "00100", "01110", "00100", "00100", "00000"),
    "=": ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    "*": ("00000", "10101", "01110", "11111", "01110", "10101", "00000"),
    "#": ("01010", "01010", "11111", "01010", "11111", "01010", "01010"),
    "$": ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
    "_": ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    "[": ("01110", "01000", "01000", "01000", "01000", "01000", "01110"),
    "]": ("01110", "00010", "00010", "00010", "00010", "00010", "01110"),
    "<": ("00010", "00100", "01000", "10000", "01000", "00100", "00010"),
    ">": ("01000", "00100", "00010", "00001", "00010", "00100", "01000"),
    "@": ("01110", "10001", "10111", "10101", "10110", "10000", "01110"),
    "|": ("00100", "00100", "00100", "00100", "00100", "00100", "00100"),
})

CHAR_W = 5
CHAR_H = 7


def text_width(text, scale):
    """Pixel width of a string at a given scale (6 px advance per glyph)."""
    return len(text) * 6 * scale - scale


def draw_text(canvas, x, y, text, scale, color):
    """Draw one line, upper-cased, left-aligned at (x, y)."""
    text = text.upper()
    cx = x
    for ch in text:
        glyph = FONT.get(ch, FONT[" "])
        for row in range(CHAR_H):
            bits = glyph[row]
            for col in range(CHAR_W):
                if bits[col] == "1":
                    canvas.fill_rect(
                        cx + col * scale, y + row * scale, scale, scale, color
                    )
        cx += 6 * scale
    return cx


def draw_text_centred(canvas, x, y, width, text, scale, color):
    """Draw one line centred inside a box starting at x of the given width."""
    w = text_width(text, scale)
    draw_text(canvas, x + max(0, (width - w) // 2), y, text, scale, color)


def wrap_text(text, scale, max_width):
    """Greedy word wrap; returns a list of lines that fit max_width."""
    words = text.upper().split(" ")
    lines = []
    current = ""
    for word in words:
        trial = word if not current else current + " " + word
        if text_width(trial, scale) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_paragraph(canvas, x, y, text, scale, color, max_width, line_gap=2):
    """Draw wrapped text; returns the y just below the last line."""
    lines = wrap_text(text, scale, max_width)
    line_h = CHAR_H * scale + line_gap
    for i, line in enumerate(lines):
        draw_text(canvas, x, y + i * line_h, line, scale, color)
    return y + len(lines) * line_h

# ---------------------------------------------------------------------------
# The news of Sunday 29 November 2026, as reported by Reuters, the BBC,
# AP, AFP and the Guardian. Saturday events are labelled as Saturday;
# today's fixtures are labelled as fixtures, never as results.
# ---------------------------------------------------------------------------

LEAD_KICKER = "SPAIN DECIDES  |  GENERAL ELECTION"
LEAD_HEADLINE = "SPAIN VOTES AS FAR RIGHT EYES POWER"
LEAD_DECK = (
    "Polls open 9am to 8pm in a snap election called over the housing "
    "crisis. Pedro Sanchez seeks another term; polls put the PP near 32% "
    "and the Socialists near 31%, with Vox near 17% and a PP-Vox pact the "
    "most likely outcome. First results are due tonight."
)

FEATURES = [
    {
        "kicker": "MYANMAR  |  AIR STRIKES",
        "headline": "DOZENS KILLED AS JETS HIT SCHOOL AND WEDDING",
        "body": (
            "Myanmar's military bombed a village school and a wedding "
            "venue, killing dozens, the opposition says, at least 30 at "
            "the school alone."
        ),
    },
    {
        "kicker": "UKRAINE  |  MOSCOW TALKS",
        "headline": "US ENVOYS MEET PUTIN AFTER TALKS WITH KYIV",
        "body": (
            "Jared Kushner and Steve Witkoff held talks in Moscow with "
            "Vladimir Putin after virtual talks with Volodymyr Zelenskyy "
            "and European negotiators."
        ),
    },
]

CARDS = [
    {
        "kicker": "TAIWAN",
        "headline": "TAIPEI STAYS WITH OPPOSITION AS DPP DOUBLES ITS COUNTIES",
        "body": (
            "Taiwan's ruling DPP doubled the cities and counties it "
            "controls in local elections, but lost the Taipei mayoral "
            "vote. Beijing said on Sunday that reunification cannot be "
            "stopped."
        ),
    },
    {
        "kicker": "GAZA",
        "headline": "TWO MSF STAFF KILLED IN STRIKE ON GAZA CLINIC",
        "body": (
            "Two staff were killed in an Israeli strike on a medical "
            "clinic in Gaza, Medecins Sans Frontieres says. Eight "
            "Palestinians were killed in Israeli attacks, reports say."
        ),
    },
    {
        "kicker": "FALKLANDS",
        "headline": "COURT REJECTS ARGENTINA BID TO HALT OIL DRILLING",
        "body": (
            "An international court rejected Argentina's request to stop "
            "British oil activity near the Falkland Islands, Reuters "
            "reports."
        ),
    },
    {
        "kicker": "LOS ANGELES",
        "headline": "QUAKE OF 5.0 RATTLES LAX; FLIGHT ABORTS LANDING",
        "body": (
            "A magnitude 5.0 quake off Manhattan Beach on Saturday shook "
            "Los Angeles, shattering windows at LAX and forcing a Delta "
            "flight to abort its landing. No major damage was reported."
        ),
    },
    {
        "kicker": "TECH",
        "headline": "OPENAI COUNTERSUES APPLE OVER DEVICE SECRETS",
        "body": (
            "OpenAI filed 12 counterclaims against Apple, accusing it of "
            "taking secrets of its unreleased AI devices through a "
            "former employee and pressuring suppliers. Apple denies it."
        ),
    },
    {
        "kicker": "NEW YORK",
        "headline": "MACY'S PARADE RETURNS FOR ITS 100TH YEAR",
        "body": (
            "The Macy's Thanksgiving Day Parade returns today, a century "
            "after the first, after storms forced its first-ever "
            "postponement on Thursday."
        ),
    },
]

# 44 one-line briefs: section tag, then the story in one short line.
BRIEFS = [
    ("ISRAEL", "Netanyahu proposes unity government; rival Eisenkot to be PM first"),
    ("UKRAINE", "Zelensky calls Trump-Putin friendship 'strange' in BBC interview"),
    ("LIBYA", "Russian flotilla turns back after warship sunk off Benghazi on 22 Nov"),
    ("IRAN", "US disables ship leaving Iran; Tehran vows to confront the blockade"),
    ("USA", "Hackers breach US Air Force flagship Cloud One platform, Reuters says"),
    ("SPAIN", "Eight migrants found dead on boat rescued off the Canary Islands"),
    ("INDIA", "Police use water cannon on protest outside Meta offices in Delhi"),
    ("HAITI", "Bukele wins fans but few results a month into El Salvador deployment"),
    ("AFGHANISTAN", "Explosion at school kills 10 students and injures more than 100"),
    ("PERU", "Eight killed in military helicopter crash, officials say"),
    ("TURKEY", "Officials 'destroyed' pro-opposition TV channel, owner tells BBC"),
    ("USA", "Two American Airlines planes clip wings before takeoff at Reagan airport"),
    ("BRITAIN", "Cyber attack forces pension and benefits systems offline, DWP says"),
    ("BELGIUM", "Google ordered to halt 'illegal' AI data centre build near Charleroi"),
    ("USA", "Regulators close United Fidelity Bank, biggest US failure since 2024"),
    ("MUSIC", "Mike Love, Beach Boys co-founder, dies at 85"),
    ("SPORT", "Wrestler Bronson Reed dies aged 38, WWE says"),
    ("USA", "New York Senate leader Andrea Stewart-Cousins dies at 76"),
    ("FOOTBALL", "Brentford thrash Man Utd 4-0 on Saturday; Pochettino still winless"),
    ("FOOTBALL", "Leeds beat Coventry 3-0; Ipswich hold Aston Villa 2-2 on Saturday"),
    ("FOOTBALL", "Chelsea lose third straight game, 3-2 at Nottingham Forest on Friday"),
    ("FOOTBALL", "Rangers go top in Scotland after 99th-minute penalty retake"),
    ("RUGBY", "New Zealand beat England in the Nations Championship on Saturday"),
    ("NBA", "Spurs edge Lakers and reach the NBA Cup knockout stage"),
    ("BOXING", "Kabayel keeps heavyweight title after challenger hurt on Saturday"),
    ("DARTS", "Humphries knocked out of Players Championship by Jonny Clayton"),
    ("COSTA RICA", "Costa Rica bars UN rapporteur from entering country for an award"),
    ("POLAND", "Poland extends controlled zone by Belarus border for 90 more days"),
    ("BELARUS", "Belarus holds 'People's Militia' drills near the Lithuanian border"),
    ("PUERTO RICO", "Thousands join 'Day of National Outrage' march"),
    ("BOLIVIA", "Bolivian workers protest against the government"),
    ("BRAZIL", "Lula to tap VP Alckmin as public security minister, sources say"),
    ("MEXICO", "Mexico weighs double-digit minimum wage rise; business warns"),
    ("CUBA", "Cargo ship sinks off Cuba; one dead and three missing"),
    ("USA", "Thanksgiving storms cut power to 800,000-plus homes in the east"),
    ("FRANCE", "Marches largely peaceful across France; turnout falls sharply"),
    ("AUSTRALIA", "Victoria poll: Labor insiders blame 'hubris'; Greens double seats"),
    ("BRITAIN", "Eight held after nearly a tonne of cocaine found in oranges"),
    ("PHILIPPINES", "Duterte murder trial reopens memories of his violent drug war"),
    ("USA", "Black Friday shoppers turn to AI for deals as malls fight back"),
    ("THAILAND", "Bangkok to ban chemical exports used in Myanmar rare-earth mining"),
    ("FOOTBALL", "St Johnstone hit seven past Dundee United on Saturday"),
    ("FOOTBALL", "Today: Merseyside derby and Arsenal v Man City top Sunday fixtures"),
    ("UKRAINE", "Russia says it downed 1,246 drones overnight; Kyiv hit a refinery"),
]

# ---------------------------------------------------------------------------
# Page layout and drawing.
# ---------------------------------------------------------------------------

MARGIN = 24
CONTENT_W = WIDTH - 2 * MARGIN


def draw_masthead(canvas):
    # Small globe emblem on the left of the nameplate.
    cx, cy, r = 62, 54, 26
    canvas.circle(cx, cy, r, BLUE)
    canvas.circle(cx, cy, r - 6, BLUE)
    canvas.line(cx - r, cy, cx + r, cy, BLUE)
    canvas.line(cx, cy - r, cx, cy + r, BLUE)
    canvas.line(cx - 18, cy - 14, cx + 18, cy - 14, BLUE)
    canvas.line(cx - 18, cy + 14, cx + 18, cy + 14, BLUE)

    draw_text_centred(
        canvas, MARGIN, 24, CONTENT_W, "THE WORLD TODAY", 5, INK
    )
    draw_text_centred(
        canvas, MARGIN, 66,
        CONTENT_W,
        "SUNDAY 29 NOVEMBER 2026  |  THE DAY'S NEWS FROM AROUND THE WORLD",
        2, RED,
    )
    canvas.hline(MARGIN, 92, CONTENT_W, INK, 3)
    canvas.hline(MARGIN, 98, CONTENT_W, INK, 1)


def draw_lead(canvas):
    y = 108
    draw_text(canvas, MARGIN, y, LEAD_KICKER, 2, RED)
    draw_text(canvas, MARGIN, y + 26, LEAD_HEADLINE, 4, INK)
    draw_paragraph(
        canvas, MARGIN, y + 66, LEAD_DECK, 2, INK, 640, line_gap=3
    )
    # Ballot-box emblem on the right of the lead story.
    bx, by = 730, 168
    canvas.rect(bx, by + 26, 150, 62, BLUE, 2)
    canvas.fill_rect(bx + 55, by + 20, 40, 14, PAPER)
    canvas.fill_rect(bx + 60, by + 8, 30, 20, WHITE)
    canvas.rect(bx + 60, by + 8, 30, 20, INK, 1)
    canvas.line(bx + 64, by + 18, bx + 70, by + 24, RED)
    canvas.line(bx + 70, by + 24, bx + 84, by + 10, RED)
    draw_text(canvas, bx + 8, by + 66, "350 SEATS AT STAKE", 1, INK)
    draw_text(canvas, bx + 8, by + 78, "176 FOR A MAJORITY", 1, INK)
    canvas.hline(MARGIN, 258, CONTENT_W, INK, 2)


def draw_features(canvas):
    col_w = (CONTENT_W - 16) // 2
    for i, feat in enumerate(FEATURES):
        x = MARGIN + i * (col_w + 16)
        y = 272
        draw_text(canvas, x, y, feat["kicker"], 2, RED)
        y = draw_paragraph(
            canvas, x, y + 22, feat["headline"], 2, INK, col_w, line_gap=2
        )
        draw_paragraph(canvas, x, y + 4, feat["body"], 2, INK, col_w, line_gap=2)
    canvas.vline(WIDTH // 2, 272, 128, MIDGREY, 1)
    canvas.hline(MARGIN, 408, CONTENT_W, INK, 2)


def draw_cards(canvas):
    col_w = (CONTENT_W - 2 * 12) // 3
    row_h = 112
    for i, card in enumerate(CARDS):
        col = i % 3
        row = i // 3
        x = MARGIN + col * (col_w + 12)
        y = 420 + row * row_h
        draw_text(canvas, x, y, card["kicker"], 2, RED)
        y = draw_paragraph(
            canvas, x, y + 20, card["headline"], 2, INK, col_w, line_gap=2
        )
        draw_paragraph(canvas, x, y + 4, card["body"], 1, GREY, col_w, line_gap=2)
        if col < 2:
            canvas.vline(x + col_w + 6, 420 + row * row_h, row_h - 8, MIDGREY, 1)
    canvas.hline(MARGIN, 644, CONTENT_W, INK, 2)


def draw_briefs(canvas):
    draw_text(canvas, MARGIN, 656, "THE DAY IN BRIEF", 2, INK)
    subtitle = "44 MORE STORIES FROM SUNDAY 29 NOVEMBER"
    draw_text(
        canvas, WIDTH - MARGIN - text_width(subtitle, 1), 659, subtitle, 1, GREY
    )
    col_w = (CONTENT_W - 24) // 2
    half = (len(BRIEFS) + 1) // 2
    for i, (tag, text) in enumerate(BRIEFS):
        col = 0 if i < half else 1
        row = i if i < half else i - half
        x = MARGIN + col * (col_w + 24)
        y = 678 + row * 14
        tag_text = tag + ": "
        draw_text(canvas, x, y, tag_text, 1, RED)
        draw_text(
            canvas, x + text_width(tag_text, 1), y, text, 1, INK
        )


def draw_footer(canvas):
    canvas.hline(MARGIN, 996, CONTENT_W, INK, 1)
    draw_text_centred(
        canvas, MARGIN, 1003, CONTENT_W,
        "SOURCES: REUTERS  |  BBC  |  AP  |  AFP  |  THE GUARDIAN",
        1, GREY,
    )


def build_page():
    canvas = Canvas(WIDTH, HEIGHT, PAPER)
    canvas.rect(8, 8, WIDTH - 16, HEIGHT - 16, INK, 2)
    draw_masthead(canvas)
    draw_lead(canvas)
    draw_features(canvas)
    draw_cards(canvas)
    draw_briefs(canvas)
    draw_footer(canvas)
    return canvas


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    canvas = build_page()
    data = encode_png(canvas.pixels, WIDTH, HEIGHT)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes)" % (path, len(data)))


if __name__ == "__main__":
    main()
