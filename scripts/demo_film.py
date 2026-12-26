#!/usr/bin/env python3
"""Turn the recording of `make demo` into demo.mp4: long waits go faster, and the film gets chapters. Needs ffmpeg."""

import json
import subprocess
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1] / "apps/web/test-results/demo"
LONGEST_WAIT = 3.0  # seconds in the film


def parts(waits: list[dict], seconds: float) -> list[tuple[float, float, float]]:
    """The whole recording as (from, to, speed)."""
    found, at = [], 0.0
    for wait in waits:
        length = wait["to"] - wait["from"]
        if length > LONGEST_WAIT:
            found += [(at, wait["from"], 1.0), (wait["from"], wait["to"], length / LONGEST_WAIT)]
            at = wait["to"]
    return [*found, (at, seconds, 1.0)]


def new_time(at: float, pieces: list[tuple[float, float, float]]) -> float:
    return sum((min(at, end) - start) / speed for start, end, speed in pieces if at > start)


def chapters(notes: dict, pieces: list[tuple[float, float, float]]) -> str:
    starts = [(new_time(one["at"], pieces), one["title"]) for one in notes["chapters"]]
    ends = [at for at, _ in starts[1:]] + [new_time(notes["seconds"], pieces)]
    text = ";FFMETADATA1\ntitle=Data Platform Flink: the demo\n"
    for (start, title), end in zip(starts, ends, strict=True):
        text += f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={start * 1000:.0f}\nEND={end * 1000:.0f}\ntitle={title}\n"
        print(f"{int(start) // 60}:{int(start) % 60:02} {title}")
    return text


def main() -> None:
    notes = json.loads((FOLDER / "demo.json").read_text(encoding="utf-8"))
    pieces = parts(notes["waits"], notes["seconds"])
    (FOLDER / "chapters.txt").write_text(chapters(notes, pieces), encoding="utf-8")
    cuts = [
        f"[0:v]trim={start:.3f}:{end:.3f},setpts=(PTS-STARTPTS)/{speed:.3f}[p{number}]"
        for number, (start, end, speed) in enumerate(pieces)
    ]
    joined = "".join(f"[p{number}]" for number in range(len(pieces)))
    graph = ";".join([*cuts, f"{joined}concat=n={len(pieces)},crop=1920:1080:0:0,fps=30,format=yuv420p[film]"])
    command = ["ffmpeg", "-y", "-loglevel", "error", "-i", "demo.webm", "-i", "chapters.txt"]
    command += ["-filter_complex", graph, "-map", "[film]", "-map_metadata", "1", "-map_chapters", "1"]
    command += ["-c:v", "libx264", "-crf", "24", "-preset", "medium", "-movflags", "+faststart", "demo.mp4"]
    subprocess.run(command, cwd=FOLDER, check=True)
    print(FOLDER / "demo.mp4")


if __name__ == "__main__":
    main()
