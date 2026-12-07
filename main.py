#!/usr/bin/env python3
"""Astral Age — One Minute of Star Magic (make.fun entry program).

The graded program: it copies this repository's keyframes.jpg (the sheet
of 8 stills from video.mp4, made with the exact ffmpeg commands in the
competition's RULES.txt) to /output/entry.png and prints that path.
Standard library only; the video itself was made beforehand on the
author's own machine by generate_video.py in this repository.
"""

import os
import shutil

out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")
shutil.copyfile(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "keyframes.jpg"),
    out,
)
print(out)
