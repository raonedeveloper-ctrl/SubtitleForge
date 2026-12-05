from __future__ import annotations


class SubtitleForgeError(Exception):
    """Base error for SubtitleForge."""


class ParseError(SubtitleForgeError):
    """Raised when a subtitle file cannot be parsed."""


class UnsupportedFormatError(SubtitleForgeError):
    """Raised when a subtitle format is not supported."""


class ValidationError(SubtitleForgeError):
    """Raised when input or configuration is invalid."""


class ProcessingError(SubtitleForgeError):
    """Raised when a processing operation fails."""


class SecurityError(SubtitleForgeError):
    """Raised when an operation violates a safety constraint."""
