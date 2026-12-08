---
name: clean-refactor
description: Refactors code to be simpler and clearer while preserving behavior exactly. Use when the user asks to clean up, restructure, simplify, or improve code without changing what it does.
---

# Behavior-Preserving Refactor

The contract: **behavior stays identical**. If you discover the user actually
wants a behavior change, stop and ask before mixing the two.

1. **Baseline** — run the tests first. If coverage is thin, characterize the
   current behavior with tests *before* touching anything (pair with the
   write-tests skill). Never refactor blind.
2. **Small steps** — one transformation at a time, tests after each:
   extract function / extract variable / inline / rename / move / split
   conditional / replace magic numbers with named constants.
3. **Prefer deleting** — dead code, duplicated logic, speculative parameters,
   commented-out remnants. The best refactor is often subtraction.
4. **Keep public interfaces stable** unless asked; if you must change one,
   list every caller you updated.
5. **Stop criteria** — when the code reads like prose, stop. Do not redesign,
   do not swap libraries, do not "improve" beyond the request.

## Report format

What moved / renamed / removed → test results before and after → any behavior
questions that surfaced.
