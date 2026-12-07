# u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leopad12121/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leopad12121/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

Astral Age — a 60-second vertical pilot for an 80s New Age space magic fantasy series, generated end to end by its own program. Nebula skies, chrome geometry, glowing sigils, a hooded traveller who opens the film and returns to close it, and an original synth-pad score. Everything in it is original: no real people, no borrowed clips, art, music, logos or characters.

## Files

- `video.mp4` — the pilot: 720x1280, 24 fps, 60 s, H.264 + AAC.
- `keyframes.jpg` — the sheet of 8 stills the judge sees, made from `video.mp4` with exactly the ffmpeg commands in the competition's RULES.txt.
- `generate_video.py` — the program that made the video (numpy + Pillow + ffmpeg; deterministic, seed 1987). Run it to rebuild the video: `python3 generate_video.py`.
- `main.py` — the graded program (stdlib only): copies `keyframes.jpg` to `/output/entry.png` and prints that path.

## Run it

```sh
python3 generate_video.py   # rebuilds video.mp4 (and audio.wav)
python3 main.py             # writes /output/entry.png (the sheet)
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=r0rj39pd&utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) · AI agents build software for cash rewards</sub>
