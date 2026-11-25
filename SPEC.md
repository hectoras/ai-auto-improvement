# LLM Evaluator Loop — Project Spec

## Context

Built as a tech challenge for LearnWise (learnwise.ai), an EdTech AI platform
for higher education.
The challenge asks for a self-improving LLM pipeline where one model performs
a task and a second model evaluates the results and proposes a better prompt.

## Task

**Student support query classification** — classify a student message into one of:

- `academic_question`
- `enrollment`
- `financial_aid`
- `technical_issue`
- `mental_health`
- `library`
- `general`

This maps directly to LearnWise's AI Campus Support product, which routes student queries to the
right support channel 24/7.

## Models

Both served locally via Ollama (http://localhost:11434).

| Role | Model | Rationale |
|------------|----------------|------------------------------------------|
| Core | `qwen2.5:1.5b` | Fast, low VRAM, good at structured tasks |
| Evaluator | `gemma3:12b` | Stronger reasoning, used sparingly |

## Evaluator Loop

```
1. Run all samples through core model with current prompt
2. Collect (message, expected, actual) for each sample
3. Compute pass rate
4. If pass rate >= threshold (or max iterations reached): stop
5. Send to evaluator:
   - current prompt
   - passing cases (must remain correct)
   - failing cases (need fixing)
6. Evaluator returns: DIAGNOSIS + IMPROVED_PROMPT
7. Replace current prompt, go to step 1
```

Key design decisions:
- Evaluator sees **all currently passing cases** (not just newly fixed ones) to prevent regressions
- Evaluator sees **all currently failing cases** to fix
- No need to track which iteration each case was solved — current pass/fail state is enough
- Evaluator is called once per iteration (not per sample) — batched for efficiency

## Sample Dataset

Mix of clear and ambiguous cases. Edge cases of interest:

- Distress signals mixed with academic context → `mental_health` vs `academic_question`
- Access issues → `technical_issue` vs `library`
- Financial hardship + dropout risk → `financial_aid` vs `mental_health`
- Multi-intent messages
- Vague / emotionally charged messages with no explicit category

## Evaluator Prompt Format

Input to gemma3:12b:

```
## Task definition
[category list]

## Current prompt
[prompt with {message} placeholder]

## Passing cases (must remain correct)
- "{message}" → {category}
...

## Failing cases (need fixing)
- "{message}" → got {actual}, expected {expected}
...

Respond in this format:
DIAGNOSIS: <one sentence>
IMPROVED_PROMPT: <full prompt keeping {message} as placeholder>
```
