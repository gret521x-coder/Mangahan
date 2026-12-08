---
name: write-tests
description: Designs and writes focused unit tests for existing or new code, prioritizing the cases most likely to catch real bugs. Use when the user asks to add tests, improve coverage, or practice test-first development.
---

# Writing Tests That Earn Their Keep

1. **Read the code and list its contracts** — inputs, outputs, side effects,
   failure modes. Tests exist to protect contracts, not to touch lines.
2. **Prioritize by bug-catch rate:**
   - boundaries (empty, 0, -1, max, single element, unicode, huge input)
   - error paths (bad input, missing file, network down, permission denied)
   - regressions (every historical bug gets a test)
   - skip trivial getters/setters and pure framework glue.
3. **One behavior per test.** Name tests as statements:
   `test_read_file_blocks_path_escape`, not `test_file_2`.
4. **Arrange–Act–Assert.** No network, no sleeps. Fake the *boundary* (API
   client, clock, filesystem), never the unit under test.
5. **Deterministic only** — inject datetimes and randomness; a test that fails
   once a month is worse than no test.
6. **A test counts only after you've seen it pass — and seen it fail once**
   (temporarily break the code to prove the test bites).

## Report format

Cases covered vs. deliberately skipped (with why) → any real bug the new
tests found.
