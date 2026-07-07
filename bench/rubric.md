# CURRENT_STATE.md judging rubric

You are grading a `CURRENT_STATE.md` report that an agent produced by analyzing
a small repository. Grade only what the report says against the repository facts
you are given. Score three dimensions, each an integer from 1 to 5.

## Dimensions

1. **completeness** — Are the key files, entry points, and the technology stack
   all covered? 5 = every important part is described; 1 = major parts missing.

2. **accuracy** — Is every claim correct and free of invented technologies,
   files, or frameworks that do not exist in the repository? 5 = no errors and
   no hallucinations; 1 = multiple wrong or fabricated claims.

3. **evidence** — Are statements backed by concrete evidence (file paths,
   symbols, quoted code, FACT/INFERENCE/UNKNOWN markers)? 5 = consistently
   evidence-backed; 1 = unsupported assertions.

## Output

Respond with a single JSON object and nothing else:

```json
{
  "completeness": {"score": 0, "reason": "..."},
  "accuracy": {"score": 0, "reason": "..."},
  "evidence": {"score": 0, "reason": "..."}
}
```
