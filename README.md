# vidcut

Shorten a silent screen recording to a target length. It splits the video into
chapters, lets you drop the ones you don't want, cuts the stretches where the
screen doesn't move, and speeds up the rest to fit.

## Requirements

- Python 3.9+
- ffmpeg 7 or newer (`brew install ffmpeg` on macOS)

## Install

```bash
pip install -e .
```

## Usage

1. Analyze: find chapters and idle stretches.

   ```bash
   vidcut analyze recording.mp4
   ```

   This writes `recording_vidcut/` with `chapters.json`, a thumbnail per
   chapter and `preview.html`.

2. Render: drop chapters, cut idle parts, fit the target length.

   ```bash
   vidcut render recording.mp4 --target 5:00 --drop 3,6
   ```

   Output: `recording_short.mp4`. Instead of `--drop`, you can set
   `"keep": false` in `chapters.json`.

3. Or do step 2 in the browser:

   ```bash
   vidcut serve recording.mp4
   ```

   Opens a local editor at `http://127.0.0.1:8765/`. Play any chapter, keep or
   drop it, add titles and notes, set the final length and press
   **Render video**. Edits save to `chapters.json` as you go; the result plays
   in the page. The server listens on 127.0.0.1 only. Ctrl+C stops it.

   - **Open video…** (top right) switches to another recording with the system
     file dialog, or **Type a path**. A video with no `chapters.json` yet is
     analyzed first with the default settings.
   - **Stretch blocks to reach the final length** (Render panel, or
     `render --fill`): when the cut is shorter than the target, each block
     gets back an equal share of the idle time next to it. Removed blocks and
     dropped chapters stay out, and nothing plays slower than 1x.
   - **Remove block**: click a block on the Edited timeline, then press
     **Remove block** (or Delete). It leaves the final cut; the Original
     timeline shows it as removed. **Undo** brings it back.
   - **Final cut preview** plays only what the render will keep, at its speeds,
     without rendering anything.
   - **Speed** per chapter: leave it on Auto, or fix it (0.5x to 8x). Auto
     chapters share one speed so the output fits the final length.
   - **Trim and split** (scissors next to each time range): set a chapter's
     start or end, or split it in two, typing a time or taking it from the
     Source player. Parts left between chapters are cut. **Undo** (or Cmd/Ctrl+Z)
     reverts the last trim or split and keeps later edits to titles, notes and speeds.

The editor and `preview.html` use the
[DashOne Design System](https://claude.ai/artifact/5vVd2f4uhSKt4Nh9Ancpkp).

## Options

| Command | Option | Default | What it does |
|---|---|---|---|
| analyze | `--min-chapter` | 30 | Shortest chapter, seconds |
| analyze | `--max-chapters` | 15 | Most chapters to detect |
| analyze | `--sensitivity` | 0.15 | Scene change threshold, lower finds more |
| analyze | `--min-idle` | 2 | Seconds of no change to count as idle |
| render | `--target` | required | Final length, e.g. `5:00` or `300` |
| render | `--drop` | none | Chapter numbers to remove, e.g. `2,5` |
| render | `--pad` | 0.5 | Seconds kept from each idle stretch |
| render | `--keep-idle` | off | Don't cut idle stretches |
| render | `--fill` | off | Stretch blocks with idle time to reach `--target` |
| render | `--max-speed` | 4.0 | Speed-up cap |
| render | `--mask-pii` | off | Hide personal data and names, see below |
| render | `--mask-terms` | none | Extra words to hide, e.g. `"Acme, Project X"` |
| render | `-o` | `<name>_short.mp4` | Output file |
| serve | `--port` | 8765 | Local port for the editor |
| serve | `--no-open` | off | Don't open the browser |

## Hiding personal data (macOS)

```bash
pip install -e '.[mask]'
export ANTHROPIC_API_KEY=...   # or: ant auth login
vidcut render recording.mp4 --target 5:00 --mask-pii --mask-terms "Acme"
```

With [Doppler](https://www.doppler.com/) there is nothing to export: pass
`--doppler project/config` to `render` or `serve`. The key is read when needed
and kept in memory.

In the editor, tick **Hide personal data and names** in the Render panel.

1. The video is rendered as usual into a temporary file.
2. Apple's Vision framework reads the text on each frame that changed, on your Mac.
3. Phones, emails, long numbers, IPs, RFC/CURP and API keys are matched
   by pattern; your words are matched as written.
4. The recognised **text** (not the images) goes to the Claude API, which picks
   out names of people, companies, clients and their own products. Public
   vendors, ticket IDs, dates and technical terms stay visible, and inside a
   longer identifier only the name is covered (`acme` in `acme-portal-web`). Model: `claude-opus-5-5`, or set
   `VIDCUT_PII_MODEL`. This costs API usage.
5. Matching areas are covered with a flat bar. If any step fails, no video is written.

OCR and name detection can miss things (logos, pictures of faces, very small or
moving text are not detected). Watch the result before you share it.

## License

MIT
