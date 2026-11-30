---
name: semantic-commit-messages
description: Write Conventional Commit messages that communicate semantic versioning impact for changes in this repository.
---

# Semantic commit messages

Use the Conventional Commits format:

```text
<type>[optional scope][!]: <short imperative summary>
```

Choose the type to communicate the SemVer impact:

- `fix:` for a backward-compatible bug fix (patch release).
- `feat:` for backward-compatible new functionality (minor release).
- Add `!` after the type or scope for an incompatible change (major release), and include a `BREAKING CHANGE:` footer describing it.
- Use other accurate conventional types such as `docs:`, `test:`, or `chore:` when the change does not affect the public API's SemVer.

Use a concise, imperative summary and an optional scope naming the affected area:

```text
fix(environment-canada): prevent forecast parsing hangs
```
