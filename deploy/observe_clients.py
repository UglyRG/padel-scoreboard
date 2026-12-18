"""Read-only local console observer. Report counts only, never station details."""
import os
import subprocess
import time


def count_stations(snapshot):
    stations = authorized = reported = 0
    for line in snapshot.splitlines():
        if line.startswith("Station "):
            stations += 1
        elif line.strip().startswith("authorized:"):
            reported += 1
            authorized += int(line.split(":", 1)[1].strip() == "yes")
    return stations, authorized if stations == reported else None


def sample():
    def iw(*args):
        return subprocess.run(["/usr/sbin/iw", "dev", "wlan0", *args],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              check=True, text=True, timeout=2, env={"LC_ALL": "C"}).stdout

    if not any(row.strip() == "type AP" for row in iw("info").splitlines()):
        return "outside AP mode"
    if os.geteuid() != 0:
        return "station check requires console administrator access"
    total, authorized = count_stations(iw("station", "dump"))
    known = authorized if authorized is not None else "unknown"
    return f"AP mode, driver stations={total}, authorized={known}"


def main():
    start = time.monotonic()
    previous = None
    samples = failures = 0
    while time.monotonic() - start < 240:
        try:
            state = sample()
            samples += 1
        except (OSError, subprocess.SubprocessError):
            state = "observation unavailable"
            failures += 1
        if state != previous:
            print(f"{time.monotonic() - start:.1f}s {state}", flush=True)
            previous = state
        time.sleep(1)
    print(f"Completed {samples} samples, {failures} errors")


if __name__ == "__main__":
    main()
