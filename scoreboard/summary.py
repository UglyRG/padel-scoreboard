"""Format the last scoreboard snapshot without assuming a match is active."""
from .engine import TEAMS


def trial_summary(state):
    match = state["match"]
    prefix = f"Trial revision {state['revision']}"
    if match is None:
        return f"{prefix} score idle"
    if match.winner is not None:
        sets = ", ".join(f"{blue}-{orange}" for blue, orange in match.sets)
        return f"{prefix} winner {TEAMS[match.winner]}, sets (Blue-Orange) {sets}"
    return (f"{prefix} score {'-'.join(match.labels)}\n"
            f"Games {match.games} serving {TEAMS[match.server]}")
