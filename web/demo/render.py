"""Render the local screen walkthrough with synchronized, optional English captions."""

import json
import re
import subprocess
import wave
from pathlib import Path

import imageio_ffmpeg

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
OUT = ROOT.parents[1] / "docs" / "Countermove.mp4"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
RATE = 24000
FPS = 10
TICK = RATE // FPS * 2


def timecode(seconds):
    minutes, ms = divmod(round(1000 * seconds), 60000)
    return f"00:{minutes:02}:{ms // 1000:02},{ms % 1000:03}"


def main():
    chapters = json.loads((ROOT / "chapters.json").read_text())
    frames, captions = [], []
    elapsed = 0
    with wave.open(str(BUILD / "narration.wav"), "wb") as audio:
        audio.setparams((1, 2, RATE, 0, "NONE", ""))
        for n, (_, _, text) in enumerate(chapters):
            raw = subprocess.check_output(
                [
                    FFMPEG,
                    "-v",
                    "error",
                    "-i",
                    f"{n}.aiff",
                    "-ar",
                    str(RATE),
                    "-ac",
                    "1",
                    "-f",
                    "s16le",
                    "-",
                ],
                cwd=BUILD,
            )
            total = (len(raw) + TICK - 1) // TICK + 8
            audio.writeframes(bytes(TICK * 3) + raw + bytes((total - 3) * TICK - len(raw)))
            for step, ticks in enumerate((total // 2, total - total // 2)):
                image = BUILD / f"{n}-{step}.png"
                frames.append(f"file '{image.name}'\nduration {ticks / FPS}")
            start = elapsed / FPS + 0.3
            sentences = re.split(r"(?<=[.!?]) ", text)
            for sentence in sentences:
                end = start + len(raw) / (2 * RATE) * (len(sentence) + 1) / (len(text) + 1)
                captions.append(
                    f"{len(captions) + 1}\n{timecode(start)} --> {timecode(end)}\n{sentence}\n"
                )
                start = end
            elapsed += total
    print(f"Duration {elapsed / FPS}s", flush=True)
    assert 120 * FPS <= elapsed <= 180 * FPS
    (BUILD / "frames.txt").write_text("\n".join(frames) + f"\nfile '{image.name}'\n")
    (BUILD / "captions.srt").write_text("\n".join(captions))
    subprocess.run(
        [
            FFMPEG,
            "-v",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            "frames.txt",
            "-i",
            "narration.wav",
            "-i",
            "captions.srt",
            "-vf",
            f"fps={FPS},format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-threads",
            "2",
            "-crf",
            "17",
            "-tune",
            "stillimage",
            "-c:a",
            "aac",
            "-b:a",
            "112k",
            "-c:s",
            "mov_text",
            "-metadata:s:s:0",
            "language=eng",
            "-movflags",
            "+faststart",
            "-t",
            str(elapsed / FPS),
            "-y",
            str(OUT),
        ],
        cwd=BUILD,
        check=True,
    )


if __name__ == "__main__":
    main()
