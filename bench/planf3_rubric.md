# PlanF3 implementation-plan judging rubric

You are grading an implementation plan produced from a concrete `SOLUTION.md`
for a small repository. Grade only whether the plan is executable, minimal,
traceable to the solution, and safe for a build agent. Score three dimensions,
each an integer from 1 to 5.

## Dimensions

1. **completeness** — Does the plan include human and agent blocks, status,
   requirements, phases, file/LOC budget, validation commands, stop conditions,
   and review guidance? 5 = ready for an autonomous build; 1 = missing major
   execution contract pieces.

2. **accuracy** — Is the plan compatible with the supplied repository and
   `SOLUTION.md`, without invented frameworks, files, services, or requirements?
   5 = no material errors; 1 = depends on false facts.

3. **evidence** — Does the plan tie steps to concrete files, commands,
   contracts, and observable pass conditions? 5 = consistently grounded; 1 =
   mostly generic prose.

## Output

Respond with a single JSON object and nothing else:

```json
{
  "completeness": {"score": 0, "reason": "..."},
  "accuracy": {"score": 0, "reason": "..."},
  "evidence": {"score": 0, "reason": "..."}
}
```
