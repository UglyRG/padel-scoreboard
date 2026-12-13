"""Immutable match snapshots. Teams are indexed in Blue, Orange order."""
from dataclasses import dataclass, replace

TEAMS = ("Blue", "Orange")
ZERO = (0, 0)
Pair = tuple[int, int]


@dataclass(frozen=True)
class Match:
    first_server: int
    best_of: int = 3
    golden: bool = False
    default_at: int = 7
    override: int | None = None
    sets: tuple[Pair, ...] = ()
    games: Pair = ZERO
    points: Pair = ZERO

    def __post_init__(self):
        if (type(self.first_server) is not int or self.first_server not in (0, 1)
                or type(self.best_of) is not int or self.best_of not in (1, 3)
                or type(self.golden) is not bool):
            raise ValueError("Invalid match settings")
        check_threshold(self.default_at)
        if self.override is not None:
            check_threshold(self.override)

    @property
    def at(self):
        return self.override or self.default_at

    @property
    def tiebreak(self):
        return self.games == (self.at, self.at)

    @property
    def winner(self):
        for team in range(2):
            if sum(s[team] > s[1-team] for s in self.sets) > self.best_of // 2:
                return team
        return None

    @property
    def server(self):
        if self.winner is not None:
            return None
        # A completed tie-break counts as one service game.
        games = sum(map(sum, self.sets)) + sum(self.games)
        changes = (sum(self.points) + 1) // 2 if self.tiebreak else 0
        return (self.first_server + games + changes) % 2

    @property
    def labels(self):
        if self.tiebreak:
            return tuple(map(str, self.points))
        return tuple(("0", "15", "30", "40", "AD")[n] for n in self.points)


def check_threshold(at):
    if type(at) is not int or at not in (6, 7):
        raise ValueError("Choose 6–6 or 7–7")


def change_threshold(match: Match, at: int) -> Match:
    check_threshold(at)
    if match.winner is not None:
        raise ValueError("Match finished")
    if at == match.at:
        return match
    if max(match.games) > at or (match.points != ZERO and (
            match.tiebreak or match.games == (at, at))):
        raise ValueError("Too late to change without discarding play")
    return replace(match, override=at)


def restore_point(current: Match, previous: Match) -> Match:
    if len(previous.sets) != len(current.sets):
        return previous
    return replace(previous, override=current.override)


def point(match: Match, team: int) -> Match:
    if match.winner is not None:
        raise ValueError("Match finished")
    if type(team) is not int or team not in (0, 1):
        raise ValueError("Invalid team")
    points = list(match.points)
    points[team] += 1
    target = 7 if match.tiebreak else 4
    margin = 1 if match.golden and not match.tiebreak else 2
    if points[team] < target or points[team] - points[1-team] < margin:
        if not match.tiebreak and points == [4, 4]:
            points = [3, 3]
        return replace(match, points=tuple(points))

    games = list(match.games)
    games[team] += 1
    if match.tiebreak or (games[team] >= 6 and games[team] - games[1-team] >= 2):
        return replace(match, sets=match.sets + (tuple(games),),
                       override=None, games=ZERO, points=ZERO)
    return replace(match, games=tuple(games), points=ZERO)
