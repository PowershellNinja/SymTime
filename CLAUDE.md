# SymTime - agent contract

## Source of truth
`SPEC.md` wins over everything else: this file, the README, code comments, issues.
If code and spec disagree, the code is wrong or the spec gets changed in the same PR,
with the reason in the PR description.

## Tier 2 here
A mistake in these areas gives a wrong result or loses data:
- Arithmetic, unit conversion and decomposition (sign-magnitude, nanoseconds last).
- Serialization round trips: canonical text, timestamp text, epoch/link JSON.
- Timelines: `==`/`hash` consistency, refusing to compare or subtract unrelated
  epochs, and `EpochGraph` link consistency.

Tier 2 changes need a red test first, a mutation check and an adversarial review.

## Gate
All of these must pass, locally and in CI, on every supported Python version (3.13+):

```
python -m pytest
python -m mypy --strict src tests
python -m ruff check .
```

## Project rules
- Zero runtime dependencies. Development tools (pytest, Hypothesis, mypy, ruff)
  are fine.
- No `float` anywhere in `src/`, neither in the calculations nor accepted as input.
- README examples come from passing tests.
- Releases go out only through the GitHub Actions trusted-publishing workflow,
  never by uploading from a local machine.
