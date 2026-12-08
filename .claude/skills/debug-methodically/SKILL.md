---
name: debug-methodically
description: Debugs failures systematically by reproducing first, isolating the cause, and verifying the fix before and after. Use when the user reports a bug, crash, failing test, or unexpected behavior.
---

# Systematic Debugging

Never guess-and-patch. Run the loop:

1. **Reproduce** — find the exact command/input that triggers it. If you can't
   reproduce it, say so and gather evidence (logs, versions, environment)
   instead of theorizing.
2. **Read the actual error** — the real stack trace and message, not the line
   the user suspects. Errors describe where the symptom appeared, not always
   where the cause is.
3. **Isolate** — shrink the input, bisect the pipeline, check what recently
   changed (`git log`, `git diff`). One variable at a time.
4. **Hypothesize** — state ONE root-cause hypothesis and the observation that
   would confirm or refute it.
5. **Verify before fixing** — run that observation. A fix for an unverified
   hypothesis is a guess with extra steps.
6. **Fix the root cause, not the symptom.** Then look for siblings: the same
   mistake pattern elsewhere in the codebase.
7. **Regression-proof** — add the failing case as a test. Run the whole suite,
   not just the new test.

## Report format

Root cause in one sentence → the evidence → the fix → proof it works.

## Anti-patterns (call these out)

- Changing several things at once (you learn nothing).
- Adding sleeps/retries to mask a race or resource leak.
- Catching exceptions just to silence them.
- "Works on my machine" with no evidence.
