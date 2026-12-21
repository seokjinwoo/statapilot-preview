# Security policy

Use the latest release and check its [code signing policy](CODE_SIGNING.md). StataPilot is a local single-user application. Stata code runs with the current user's privileges. Do not forward the local port or run untrusted notebooks.

To report a security issue, use the repository Security tab if private reporting is available. Otherwise open an issue asking the maintainer for a private reporting channel, without including any vulnerability details, credentials, datasets, paths or logs. Include the affected version and a minimal, sanitized description privately. For suspected installer tampering, stop using the file and report its release tag and checksum. Never share signing credentials.

The maintainer reviews reports, investigates affected releases, and coordinates with signing providers when applicable. No fixed response time is guaranteed.
