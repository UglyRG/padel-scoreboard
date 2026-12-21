"""64×32 palette frames shared by the simulator and future panel adapter."""
from .engine import Match, TEAMS

PALETTE = ("#000000", "#228aff", "#ff871c", "#ffffff")
# Each octal digit encodes one three-pixel row.
FONT = dict(zip("0123456789- ADEGLMNORSTUWYB",
                "75557 26227 71747 71717 55711 74717 74757 71111 75757 75717 "
                "00700 00000 25755 65556 74747 74557 44447 57755 57555 75557 "
                "65765 74717 72222 55557 55575 55222 65656".split(), strict=True))


class Canvas:
    def __init__(self):
        self.rows = [bytearray(64) for _ in range(32)]

    def text(self, value, center, top, color, size=1, scroll=None):
        width = (4 * len(value) - 1) * size
        start = center - width // 2
        if scroll is not None:
            start = 46 - int(scroll * 12) % (width + 40)
        elif start < 0 or start + width > 64:
            raise ValueError("Text outside frame")
        for i, char in enumerate(value):
            for y, bits in enumerate(FONT[char]):
                for x in range(3):
                    if int(bits) & (4 >> x):
                        left = start + (4*i + x)*size
                        for col in range(left, left + size):
                            if scroll is None or 7 <= col < 46:
                                for row in range(top+y*size, top+(y+1)*size):
                                    self.rows[row][col] = color

    def frame(self):
        return tuple(bytes(row) for row in self.rows)


def state_frame(state):
    if state.get("shutdown"):
        canvas = Canvas()
        if state["goodbye"]:
            canvas.text("BYE", 32, 9, 3, 3)
        return canvas.frame()
    if state.get("undone") and state["elapsed"] < 1.2:
        canvas = Canvas()
        canvas.text("UNDO", 32, 9, 3, 3)
        return canvas.frame()
    return render(state["match"], state["elapsed"], state["previous"])


def render(match: Match | None, seconds=0, previous=None):
    canvas = Canvas()
    if match is None:
        canvas.text("READY", 32, 11, 3, 2)
    elif match.winner is not None:
        canvas.text(TEAMS[match.winner].upper(), 32, 2, match.winner+1, 2)
        a, b = match.sets[int(seconds / 2) % len(match.sets)]
        canvas.text(f"SET {a}-{b}", 32, 19, 3, 2)
    elif previous and seconds < 1.4 and len(match.sets) > len(previous.sets):
        a, b = match.sets[-1]
        canvas.text(f"SET {a}-{b}", 32, 11, 1 if a > b else 2, 2)
    elif previous and seconds < 1.1 and sum(match.games) > sum(previous.games):
        team = int(match.games[1] > previous.games[1])
        canvas.text("GAME", 32, 11, team+1, 2)
    else:
        for i, label in enumerate(match.labels):
            y = i * 16
            if match.server == i:
                for row in canvas.rows[y+6:y+10]:
                    row[1:5] = bytes([3])*4
            size = min(3, 39 // (4*len(label)-1))
            canvas.text(label, 26, y+(16-5*size)//2, i+1, size or 1,
                        None if size else seconds)
            canvas.text(str(match.games[i]), 55, y+3, i+1, 2)
    return canvas.frame()
