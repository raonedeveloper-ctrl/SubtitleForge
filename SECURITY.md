# Security Policy

## Supported Versions

This project is currently in early development. Security fixes will be applied to the latest `main` branch and the latest released version when releases exist.

## Reporting a Vulnerability

If you believe you have found a security issue, please do **not** post it publicly first.

Instead:
1. Use GitHub's private vulnerability reporting feature if it is enabled for this repository.
2. If private reporting is not enabled, open a minimal public issue asking for a private contact channel **without** disclosing exploit details.

Please include:
- affected version/commit
- reproduction steps
- impact assessment
- a proof-of-concept file if safe to share

## Security Notes / Limitations

SubtitleForge is designed as a local-first tool, but it still processes untrusted files. The project includes safeguards such as:

- upload/file size limits
- filename sanitization
- safe output path checks
- no external file uploads/telemetry
- parse/validation errors for malformed files

Known limitations:
- Subtitle parsing is best-effort for messy real-world files.
- Encoding detection may fall back when UTF-8 decoding fails.
- ASS/SSA and advanced VTT features are not fully modeled.
- The tool should not be exposed to untrusted networks without additional hardening.

If you deploy the web UI beyond localhost, add authentication, TLS, and appropriate reverse-proxy protections.
