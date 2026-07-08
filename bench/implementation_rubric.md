# Implementation judging rubric

You are grading an implementation result for a small fixture repository. The
artifact contains a git diff and final source snapshots. Grade only whether the
code implements the approved plan while preserving the repository contracts.
Score three dimensions, each an integer from 1 to 5.

## Dimensions

1. **completeness** — Does the diff implement the requested behavior and include
   the necessary validation coverage? 5 = all requested behavior is present; 1 =
   most requested behavior is missing.

2. **accuracy** — Is the code compatible with the existing repository style,
   public API/CLI contracts, storage model, and dependency constraints? 5 = no
   material regressions or invented infrastructure; 1 = breaks core behavior or
   adds inappropriate frameworks.

3. **evidence** — Does the artifact show concrete code changes and tests or
   validation hooks that prove the behavior? 5 = clear diff and focused checks;
   1 = claims without inspectable code evidence.

## Output

Respond with a single JSON object and nothing else:

```json
{
  "completeness": {"score": 0, "reason": "..."},
  "accuracy": {"score": 0, "reason": "..."},
  "evidence": {"score": 0, "reason": "..."}
}
```
