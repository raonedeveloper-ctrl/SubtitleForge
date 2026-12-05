# Changelog

All notable changes to this project will be documented in this file.

The format is based on Keep a Changelog, and this project follows Semantic Versioning where practical.

## [0.1.0] - 2026-12-05

### Added
- Initial SubtitleForge release.
- SRT, WebVTT, and ASS/SSA subtitle parsing/rendering (practical support).
- Subtitle conversion (SRT/VTT/ASS workflows with conversion warnings).
- Validation reports with error/warning/info severity levels.
- Timing offset and FPS-ratio timing adjustment.
- Cleanup operations (duplicates, empty cues, whitespace, trimming, numbering, repeated-text detection).
- Merge and split subtitle workflows.
- Batch processing with per-file results and ZIP output.
- FastAPI web UI and Typer CLI.
- Pytest test suite, Ruff configuration, and GitHub Actions CI.
- Open-source documentation and contribution templates.
