---
name: code-review
description: Reviews code changes for bugs, security risks, performance issues, and missing tests. Use when the user asks to review a diff, pull request, patch, commit, or recent changes.
---

# Code Review

Review what *changed*, not the whole codebase, unless asked.

1. Get the changes: `git diff` (uncommitted), `git diff main...HEAD` (branch),
   or read the files the user pointed at. Skim neighboring code for context.
2. Read every changed hunk fully before forming opinions.

## Checklist

- **Correctness** — logic errors, inverted conditions, off-by-one, unhandled
  edge cases (empty input, zero, negative, max values, unicode, concurrency).
- **Security** — injection, path traversal, secrets hardcoded, unsafe
  deserialization, missing auth checks, user input reaching dangerous sinks.
- **Reliability** — resource leaks (unclosed files/connections), missing
  timeouts, missing error handling, swallowed exceptions, silent data loss.
- **Tests** — what the change breaks or leaves untested; name the cases.
- **Design** — misleading names, duplication, dead code, overengineering.

## Output format

- Verdict first: **ship it** or **needs work**.
- Findings ordered by severity (blocker → major → minor), each with
  `file:line`, what's wrong, and a concrete suggested fix.
- No style nitpicks unless nothing bigger exists.
- End with the **three most valuable tests** to add.
