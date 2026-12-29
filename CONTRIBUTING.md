# Contributing to Reva

Reva is a voice-first, memory-first personal AI operating system. Contributions should keep that focus: fast local reflexes, clear memory handling, and privacy by default.

## Ground rules

- Never commit secrets, API keys, personal data, or local memory files. Check `.gitignore` before adding new data paths.
- Keep changes small and focused; one logical change per commit.
- Describe what changed and how you verified it in the commit message or pull request.

## Before you commit

1. Run the relevant tests or a quick manual smoke check for the area you touched.
2. Make sure no generated files, caches, or environment files are staged.
3. Update the README or docs when behaviour visible to users changes.

## Style

- Prefer readable code over clever code; add a short comment where intent is not obvious.
- Keep module boundaries clear between voice input, memory, and action execution.
