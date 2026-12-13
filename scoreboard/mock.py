"""Run python -m scoreboard.mock and enter b/o/u/q at the prompt."""
from .engine import Match, point
from .display import render, PALETTE


def main():
    history = [Match(0)]
    colors = [f"\033[48;2;{r};{g};{b}m  " for r, g, b in
              (bytes.fromhex(c[1:]) for c in PALETTE)]
    while True:
        for row in render(history[-1]):
            print("".join(colors[p] for p in row) + "\033[0m")
        action = input("Blue [b] Orange [o] Undo [u] Quit [q] > ").lower()
        if action == "q":
            return
        if action == "u" and len(history) > 1:
            history.pop()
        if action in ("b", "o") and history[-1].winner is None:
            history.append(point(history[-1], int(action == "o")))


if __name__ == "__main__":
    main()
