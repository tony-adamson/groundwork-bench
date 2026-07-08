# SOLUTION.md judging rubric

You are grading a `SOLUTION.md` design that an agent produced for a small
repository and a concrete user request. Grade only whether the design is useful,
minimal, accurate, and evidence-backed for that request. Score three dimensions,
each an integer from 1 to 5.

## Dimensions

1. **completeness** — Does the design cover the requested change, preserved
   contracts, non-goals, risks, and validation? 5 = complete enough for an
   implementation planner; 1 = major design obligations missing.

2. **accuracy** — Are the claims compatible with the repository facts and free
   of invented frameworks, files, services, or requirements? 5 = no material
   errors or hallucinations; 1 = design depends on false repository facts.

3. **evidence** — Does the design tie decisions to concrete files, symbols,
   current behavior, constraints, and observable checks? 5 = consistently
   evidence-backed; 1 = unsupported architecture assertions.

## Output

Respond with a single JSON object and nothing else:

```json
{
  "completeness": {"score": 0, "reason": "..."},
  "accuracy": {"score": 0, "reason": "..."},
  "evidence": {"score": 0, "reason": "..."}
}
```
