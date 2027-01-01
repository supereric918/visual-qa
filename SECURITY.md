# Security Policy

## Local-Only Design

`visual-qa` is built for inspecting **local HTML files** and **loopback dev servers** (`127.0.0.1`, `localhost`, `::1`) inside an ephemeral, isolated headless browser context:

- It never reads or reuses your everyday browser profile, cookies, or login sessions.
- The Chromium sandbox is **enabled by default**. `--no-sandbox` is only passed when you explicitly opt in via `--no-sandbox` or `VISUAL_QA_NO_SANDBOX=1` (for example, inside restricted Docker containers).
- By default (`not --allow-remote`), Chromium runs with `--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1, EXCLUDE ::1` alongside the browser route guard (`blockedbyclient`), blocking non-local HTTP(S) requests, redirects, WebSocket connections, WebRTC lookups, and DNS prefetching.
- Remote scanning is disabled unless the user explicitly passes `--allow-remote` for their own preview URL. **Do not pass `--allow-remote` for untrusted third-party URLs**, as it relaxes both the route guard and the host-resolver block so the audited page can load arbitrary remote origins and resources.
- No telemetry, no analytics, and no automatic cloud uploads exist anywhere in this package.
- If you audit untrusted HTML or ever enable `--no-sandbox`, run `visual-qa` inside an isolated container or VM.

## Reporting a Vulnerability

Please **do not** open a public issue for security vulnerabilities.

Email details and reproduction steps to **supereric918@gmail.com** with the subject line `[visual-qa security] <short summary>`.

You will receive an acknowledgment as soon as possible, along with next steps for reproducing, fixing, and coordinating disclosure.

## Supported Versions

| Version | Supported |
|---|---|
| `0.1.x` | Yes |
