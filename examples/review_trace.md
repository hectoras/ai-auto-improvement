# Review trace — Review #1

This is a real trace from a live session. Review #1 was the first improvement
cycle, triggered after three samples had been classified by the core model
(qwen2.5:1.5b) using the initial seed prompt.

---

## Active prompt at time of review (Prompt #1)

```
You are a student support classifier.
Classify the following student message into exactly one of these categories:
- academic_question
- enrollment
- financial_aid
- technical_issue
- mental_health
- library
- general

Respond with only the category name, nothing else.

Message: {message}
```

---

## Samples reviewed (3 unreviewed samples for Prompt #1)

| # | User message | Core model (computed) | Evaluator | Correct? |
|---|---|---|---|---|
| 1 | "I cannot access my course materials, the page keeps showing an error" | technical_issue | technical_issue | ✅ |
| 2 | "When is the deadline for the final assignment?" | academic_question | academic_question | ✅ |
| 3 | "I am not able to access the course materials" | academic_question | technical_issue | ❌ |

The evaluator (gemma3:12b) independently re-classified each message.
Sample #3 was flagged: the core model predicted `academic_question` but the
evaluator expected `technical_issue`.

---

## Evaluator response (improvement request)

The evaluator was sent the current prompt, the two passing cases, and the one
failing case, then asked to diagnose the failure and propose an improved prompt.

**DIAGNOSIS:** The model failed to recognize "access" combined with an inability
statement as a technical issue, misclassifying it as an academic question.

**IMPROVED_PROMPT:**
```
You are a student support classifier.
Classify the following student message into exactly one of these categories:
- academic_question
- enrollment
- financial_aid
- technical_issue
- mental_health
- library
- general

Respond with only the category name, nothing else. Consider keywords like
"access," "error," and "login" as indicators for `technical_issue`.

Message: {message}
```

---

## Outcome

- Review #1 marked `promoted = true`
- Prompt #2 created with change reason: *"evaluator found 1/3 misclassified samples"*
- Prompt #2 promoted at `2026-11-25 15:43:37`
- All subsequent `/process` requests use Prompt #2 (or a later version)
