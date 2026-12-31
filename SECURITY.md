# Security Policy

Reva is a voice-first, memory-first personal AI assistant, so it may handle
sensitive personal data such as voice input, conversation history, and stored
memories. Please treat security and privacy issues in this project seriously.

## Reporting a vulnerability

Please do not open a public issue for a security or privacy vulnerability.
Instead, report it privately to the repository owner through GitHub so it can
be reviewed and fixed before details are shared publicly.

When reporting, please include:

- A short description of the issue and where it occurs
- Steps to reproduce it, if possible
- The potential impact (for example, exposed personal data or credentials)

Please do not include real personal data, passwords, API keys, or other
secrets in your report. Use dummy data in any example.

## Handling secrets and personal data

- Never commit API keys, tokens, passwords, or `.env` files to this repository.
- Keep local memory stores, voice recordings, and personal data files out of
  version control (see `.gitignore`).
- If a secret is ever committed by mistake, rotate/revoke it immediately;
  removing it from the latest commit is not enough.
