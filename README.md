# SubtitleForge

SubtitleForge is a privacy-first, local subtitle processing toolkit for converting, validating, timing-adjusting, cleaning, merging, splitting, and batch-processing subtitle files.

It is built for people who work with subtitles regularly (video editors, YouTubers, filmmakers, educators, translators, and content creators) and want a reliable local tool instead of uploading subtitle files to random web services.

## Why SubtitleForge

Subtitle workflows often break in small but expensive ways:
- format conversions lose structure or fail on messy real-world files
- timestamps drift after edits and need precise offsets
- duplicate/empty cues and numbering issues slip through
- batch jobs are tedious to do one file at a time

SubtitleForge focuses on practical subtitle operations with a local-first design, clear validation reports, and both a web UI and CLI.

## Features

- **Subtitle format support (practical):** SRT, WebVTT (`.vtt`), ASS/SSA (ASS/SSA parsing + export; conversion support where practical)
- **Conversion:** SRT ↔ VTT, ASS/SSA → SRT/VTT, SRT/VTT → ASS (with warnings when styling/metadata cannot be represented)
- **Validation:** timestamps, negative/invalid ranges, overlaps, empty cues, duplicates, ordering, sequence numbering, long-line/readability warnings, encoding fallback warnings
- **Timing tools:** global millisecond offset (positive/negative), preview before export, FPS-ratio conversion (with rounding warning)
- **Cleanup:** remove duplicates, remove empty cues, normalize whitespace, trim text, fix numbering, detect repeated text (reported)
- **Merge/Split:** merge multiple files chronologically with overlap/simultaneous-dialogue warnings; split by millisecond timestamps into a ZIP
- **Batch processing:** convert/validate/offset/clean multiple files, per-file success/failure report, ZIP download/output
- **Interfaces:** local web UI (FastAPI + vanilla JS) and CLI (Typer)
- **Privacy-first:** no telemetry, no external APIs, no cloud upload requirement

## Screenshots

> Screenshots are not included in this repository yet. After running the app locally, you can capture screenshots and place them in `docs/screenshots/`.

- `docs/screenshots/dashboard.png` (placeholder)
- `docs/screenshots/validation.png` (placeholder)
- `docs/screenshots/batch.png` (placeholder)

## Project Status

SubtitleForge is an early, functional open-source project. Core parsing/conversion/validation/timing/cleanup/merge/split/batch flows are implemented and tested, but subtitle ecosystems are messy in the real world. See **Limitations** for honest boundaries.

## Requirements

- Python 3.10+ (CI configured for 3.10, 3.11, 3.12, 3.13)
- No API keys
- No database
- No external services

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/raonedeveloper-ctrl/subtitleforge.git
cd subtitleforge
```

### 2. Create and activate a virtual environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS/Linux:**
```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install SubtitleForge

```bash
pip install -e ".[dev]"
```

## Quick Start

### Run the web UI

```bash
subtitleforge serve
```

Then open: `http://127.0.0.1:8000`

### Use the CLI

```bash
subtitleforge --help
```

## CLI Usage Examples

### Convert a subtitle file

```bash
subtitleforge convert input.srt --to vtt -o input.vtt
```

### Validate a subtitle file

```bash
subtitleforge validate input.srt
```

JSON report:

```bash
subtitleforge validate input.srt --json
```

### Shift timing by +1.5 seconds

```bash
subtitleforge offset input.srt --ms 1500
```

Preview the offset without writing:

```bash
subtitleforge offset input.srt --ms -500 --dry-run
```

### Clean a subtitle file

```bash
subtitleforge clean input.srt --remove-duplicates --remove-empty-cues --normalize-whitespace --trim-text
```

Preview cleanup changes:

```bash
subtitleforge clean input.srt --remove-duplicates --dry-run
```

### Merge subtitles

```bash
subtitleforge merge part1.srt part2.srt -o merged.srt
```

### Split a subtitle at timestamps (milliseconds)

```bash
subtitleforge split movie.srt --at 60000,120000 -o ./split-output
```

### Batch convert a folder

```bash
subtitleforge batch ./subtitles --op convert --to vtt -o ./out
```

### Batch validate recursively and create ZIP

```bash
subtitleforge batch ./subtitles --op validate --recursive --zip -o ./out
```

### Batch timing offset

```bash
subtitleforge batch ./subtitles --op offset --ms -250 -o ./out
```

## Web Interface Usage

1. Start the server with `subtitleforge serve`.
2. Open `http://127.0.0.1:8000`.
3. Choose a tool from the sidebar (Convert, Validate, Timing, Cleanup, Merge/Split, Batch).
4. Upload one or more subtitle files.
5. Use **Preview** where available before downloading.
6. Download the processed file (or ZIP for split/batch).

The web UI processes files through the local SubtitleForge API running on your machine.

## Supported Formats

| Format | Read | Write | Notes |
|---|---:|---:|---|
| SRT (`.srt`) | Yes | Yes | Primary format. Sequence numbering can be normalized. |
| WebVTT (`.vtt`) | Yes | Yes | Basic cue settings/IDs are preserved when parsing VTT; some advanced features may be simplified. |
| ASS (`.ass`) | Yes | Yes | Dialogue text/timing/styles metadata are parsed. Conversion to plain-text formats drops styling/positioning overrides. |
| SSA (`.ssa`) | Yes (best-effort) | Limited | Treated similarly to ASS where practical; export defaults to `.ass` in most workflows. |

### Conversion Notes

- ASS/SSA → SRT/VTT: text and timing are preserved; styling/override tags/positioning are not.
- VTT → SRT: cue settings/IDs/style blocks may be lost.
- SRT/VTT → ASS: output uses default ASS styling.

SubtitleForge warns when a conversion may lose format-specific information.

## Limitations

- This is a local tool, not a full subtitle authoring suite.
- ASS/SSA support is practical but not a complete implementation of every advanced Aegisub feature.
- Complex VTT features (regions/advanced styling) are not fully modeled.
- FPS conversion uses a timestamp ratio and millisecond rounding; frame-accurate workflows should be reviewed manually.
- Encoding detection is best-effort (UTF-8 is preferred). A warning is shown when fallback decoding is used.
- The web UI currently shows batch summary in-page and includes detailed per-file results in the downloaded `batch-report.json`.
- No automatic subtitle translation or speech-to-text (by design; local-first and no external APIs).

## Security & Privacy

- Files are processed locally.
- No telemetry or analytics.
- No external API calls for subtitle processing.
- Upload size limits and batch limits are enforced.
- Filenames are sanitized.
- Output paths are constrained to safe directories in CLI/batch writes.
- The web API does not expose arbitrary filesystem paths for download.
- Malformed inputs are handled as parse/validation errors (not executed).

See [SECURITY.md](SECURITY.md) for reporting and limitations.

## Development Setup

```bash
pip install -e ".[dev]"
```

Run the app:

```bash
subtitleforge serve
```

## Testing

Run tests:

```bash
pytest
```

Run tests with coverage:

```bash
pytest --cov=subtitleforge --cov-report=term-missing
```

## Linting & Formatting

```bash
ruff check .
ruff format .
```

## Project Structure

```text
src/subtitleforge/
  api/        # FastAPI app and routes
  cli/        # Typer CLI
  parsers/    # SRT/VTT/ASS parsers and renderers
  services/   # conversion, validation, timing, cleanup, merge/split, batch
  web/        # Jinja2 template + static assets
tests/        # pytest test suite
```

## Roadmap

- More ASS/SSA round-trip fidelity (styles/events metadata)
- Richer VTT cue settings/region handling
- Side-by-side diff preview in web UI
- Subtitle shift by frame number with media FPS presets
- Optional bilingual subtitle merge/alignment helpers
- More real-world fixture corpus and fuzz tests

## Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

## License

MIT License. See [LICENSE](LICENSE).
