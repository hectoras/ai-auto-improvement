# AI Auto-Improvement

A FastAPI service that makes use of structured LLM outputs for classifying
student support requests, paired with a background prompt-improvement loop.

The service classifies incoming student messages into intent categories and
runs a background loop that evaluates those classifications, detects errors,
and automatically promotes improved prompts when it finds a better one.

The system works on top of an Ollama endpoint (`POST /api/generate`).

## The system

The primary system receives a message provided by a student (for example,
"I cannot log into the portal"), which is then embedded into a classification
prompt that gets forwarded to a LLM. The forwarded message asks the LLM to
classify it into one of seven categories (listed in the prompt itself),
therefore producing an _intent_. We'll refer to this LLM as the
_classification model_.

Upon response, the _intent_ is then forwarded as the response for the request,
and stored in the DB together with the original user message, a reference to
the prompt used to generate the response and the current timestamp. We refer
to this data as _samples_.

Additionally, the system runs a background loop within an asyncio task that,
every few seconds (configurable, defaults to 30), pulls newly-received samples
from the DB and processes them against another LLM in order to assess whether
they were correctly classified. Specifically, on each tick, the task:

1. Fetches the currently-active prompt and all samples associated with it that
   haven't been reviewed yet.
2. Re-classifies each sample using a more capable evaluator model.
3. Records the results as a review: what category the evaluator chose for the 
   user prompt, and whether it matches the one originally used in the service
   response.
4. If any samples were misclassified, it asks the evaluator to provide an
   improved prompt; if the evaluator returns a parseable improved prompt,
   it saves it to the DB and _promotes_ it (it becomes the new active prompt
   for all future classifications).

The whole improvement cycle is a single database transaction. If anything fails mid-cycle (crash, timeout, bad LLM output), the transaction rolls back and the unreviewed samples are picked up again on the next tick.

Please note that the current implementation does not verify whether the new
prompt behaves better than the previous one; that is, the new active prompt is
not assessed through the _classification model_ to check whether
previously-misclassified samples are now correctly classified according to the
_evaluation model_ before swapping them.

A suggested improvement would be to automatically run every recorded sample for
the old model (both those correctly and incorrectly classified) against the
to-be-promoted model and only promote it if the new one scores better, asking
the evaluator to iterate on the new prompt until the result improves or a
number of attempts are reached.

---

## Main components

The main system components are the `ClassifyService` and the
`ImprovementService`, which respectively implement the logic to classify a
user-provided prompt and to run the improvement feedback loop against all
previously-unclassified samples.

To do so, they leverage in other services from the infrastructure layer to
issue requests against the LLMs and retrieve & store data in the SQLite DB.

The application is structured as an `app.py` entrypoint and several component
classified under distinct main layers. `app.py` serves as the _composition root_,
and is responsible for first wiring up services and then starting both the
background classification task (the "loop") and the HTTP server.

Apart from the composition root, the rest of the application is structured into
three layers as follows:

### Domain layer

Holds a set of small set of core concepts and logic that is independent of
transport and database concerns:

- A set of entities implemented as data classes (`Prompt`, `Sample`,
`Review` & `ReviewSample`)
- An enum with the fixed list of intents (`academic_question`, `enrollment`,
 `financial_aid`, etc)
- A simple parser for responses coming from the evaluator LLM used to
  extract the improved prompt from its responses.

### Infrastructure

Holds logic related to configuration, as well as communications with the DB and
LLMs:

- A `Config` class and an associated `DotEnvConfigProvider` used to read the
  static configuration information from `.env` files.
- An `orm` package implementing SQLAlchemy mapping classes matching the tables in
  the DB, as well as repository classes that make use of them in order to retrieve
  information; repositories translate method calls in terms of domain entities
  back into ORM models and vice versa to maintain details about the underlying
  DB tables model and chosen ORM isolated from higher layers.
- A `db` package with helper functions to initialize and obtain database
  connections through SQLAlchemy async engine ("sessions"), as well as a seeder
  to initialize the DB on the first boot.

Additionally, this layer contains an Ollama client class used to communicate with
the LLMs.

### Application

Holds concerns related to user-facing HTTP endpoints, and is structured as
follows:

- A `controller` namespace holding HTTP controllers; specifically, the files here
  expose factory methods returning FastAPI routers for the different endpoints.
  these factory methods themselves receive other factory methods for obtaining
  service and repository instances, and hardcode the URL path they relate to.

- A `service` namespace holding Application services responsible for high-level
  logic that stores and retrieves data from repositories and wraps calls to the
  Ollama client (`ClassifyService` and `ImprovementService`). This namespace 
  also hold the implementation of _the loop_, that is, the logic that runs in
  the background and periodically pulls all unreviewed samples for the
  currently-active prompt and, if there are discrepancies, uses the evaluator
  LLM to generate a better prompt.

Additionally, this layer holds Pydantic models with shapes for HTTP requests
and responses, used by FastAPI to validate incoming JSON and validate outgoing
responses.

---

## Functionality

### Running the service

```bash
# Install dependencies
uv sync

# Start Ollama and pull the required models
ollama pull qwen2.5:1.5b   # core model (fast, used on every request)
ollama pull gemma3:12b     # evaluator model (used in the background loop)

# Copy and edit config
cp .env.example .env

# Run
uv run python -m ai_auto_improvement
```

The service starts on `http://localhost:8001` by default.

### Endpoints

#### **`POST /process`**

This endpoint receives a student message and classifies it using the
currently-active classification model.

```http
POST /process
Content-Type: application/json

{ "user_message": "I cannot log into the student portal" }
```

```json
{ "intent": "technical_issue", "prompt_id": 2 }
```

#### **`GET /health`**

A simple HTTP endpoint used to verify whether the service is running and
the last time the background loop ran.

Responses follow IETF's [Health Check Response Format for HTTP
APIs](https://www.ietf.org/archive/id/draft-inadarei-api-health-check-06.html)

#### `GET /prompts`**

List all prompt versions, including whether a prompt is the active one, the
date it was created and whether it is the currently-active prompt for user
requests.

**`GET /samples?offset=0&limit=20`**

Paginated sample list.

Each item includes the full prompt used to classify it and, if the background
loop has evaluated it, its review result.

### Intent categories

- `academic_question`
- `enrollment`
- `financial_aid`
- `technical_issue`
- `mental_health`
- `library`
- `general`

If the LLM returns something outside this set, the service defaults to `general`
and logs a warning.

### Running the tests

```bash
# Unit and integration (no Ollama required)
uv run pytest tests/unit tests/integration

# End-to-end (requires Ollama running with both models)
uv run pytest tests/e2e -m e2e
```

---

## Failure scenarios

### Ollama is unavailable or times out

`OllamaClient` wraps all `httpx` exceptions into a typed `OllamaError`.

- For `/process`, the controller catches `OllamaError` and returns an HTTP 503
  response with a stable error message.
- In the _improvement loop_, exceptions are caught by the loop runner instead of
  `ImprovementService`, get logged and the loop continues on the next tick. In
  case of error, the transaction is not committed and to partial DB state is left
  behind.

### No active prompt

On startup, the DB seeder inserts a default prompt and promotes it.

If, for some reason, no promoted prompt exists, `ClassifyService.classify()`
raises `RuntimeError("No active prompt found")`, which the controller turns into
a 503. The improvement loop logs a warning and skips the cycle.

### LLM returns an unexpected intent

In case an unexpected value is returned by the LLM, it gets silently mapped to
the fallback `Intent.GENERAL` value, which makes the application layer to log a
warning so it's visible in monitoring. The request still completes successfully.

### Evaluator can't propose an improved prompt

If the evaluator response doesn't contain an `IMPROVED_PROMPT:` marker, of if
no improved prompt is found after that, the prompt being evaluated is marked as
not promoted, and all samples that are part of that batch won't get evaluated again.

### Crash mid-improvement cycle

The entire cycle is a single SQLAlchemy transaction with one `commit()` at the end.

A crash before the commit rolls back all writes atomically, so no half-written
reviews nor phantom promotions get recorded. The unreviewed samples are picked up
again on the next tick.

### What's deliberately not handled

- **Persistent Ollama failures**: if Ollama stays down for hours, samples accumulate
  and the loop keeps retrying. There is no dead-letter queue or alert. In a
  production deployment an alerting threshold would be required.

- **Prompt quality regression**: the evaluator is asked to "try to keep passing cases correct", but there's no hard accuracy gate. A new prompt is promoted as long as it fixes at least one misclassification. A more cautious approach would require net accuracy improvement above a threshold.

- **DB unavailability**: SQLite is file-local. If the file is missing or corrupt at startup, the service fails to start. This is intentional for a local prototype.

---

## Trade-offs

**SQLite over PostgreSQL**: simplest possible setup for a local prototype.

The async driver (`aiosqlite`) keeps the code compatible with PostgreSQL
(swapping the connection string is the only required change). SQLite's lack of
proper concurrent writers would become a problem under real load.

**No accuracy threshold for promotion**, since it was not requested in the spec

The current behavior (promote on any net improvement) does not include a
backtesting step against existing samples, under the assumption that the evaluator
LLM is capable of producing something better.

**Single background loop, single process**

A single async task keeps the operational footprint minimal but the trade-off is
that a slow response from the evaluator LLM may block the loop since it works on a
sequential basis. Note the loop waiting asynchronously for LLM responses does not
block incoming user HTTP requests from being processed.

For production, you'd move the loop to a separate worker OS process with its own
retry and observability.

**Softened evaluator prompt**:

The improvement prompt asks the evaluator to "try to keep" previously-correct
classifications rather than strictly requiring it.

This is intentional, and avoids the evaluator refusing to propose improvements
when it can't guarantee that it won't produce regressions (therefore avoiding
getting stuck in a local optimum due to requiring strict non-regression on every
sample). Accepting occasional regressions on individual samples is allowed if
net accuracy improves.

---

## AI tooling

Claude Code was used for the implementation under guidance. It was initially used
to produce a throw-away implementation different from the current one in order
to familiarize myself with the problem, then used it to produce the current
implementation, which reused parts of that one.

Before that, it was also used to familiarize myself with the problem before
jumping into coding. Specifically, I used the agent for quickly getting
classification prompts that were likely to fail on less-capable models: Claude
Code (Sonnet 4.6) was able to correctly identify prompts that failed under the
core model (Qwen 2.5) but worked under the evaluator model (Gemma 3). 

Friction points were found on fuzzy or architectural topics, such as when
implementing the data schema: the agent was not able to fully understand the
split between the infrastructure layer and the ORM-agnostic domain layer, and
certain concerns such as domain vs application services required some
iterations until I was able to make the agent get them right. In hindsight,
I should have explicitly explained some of these concerns in written form in
[CLAUDE.md](./CLAUDE.md), which I didn't due to a lack of time.

---

## Time spent

| What | Time spent |
|--------------------------------------------------------------------|------------|
| Project skeleton: DB seed, linters & ORM setup  | 1 h  |
| Implementation: Core endpoint (/process) | 0.75 h |
| Implementation: Initial review loop end-to-end | 0.75 h |
| Implementation: Logging, traces, improve error handling, tests | 0.75 h |
| Implementation: Additional endpoints, refactor to use domain types | 1 h |
| Documentation: README.md (this file) | 1 h |
|--------------------------------------------------------------------|------------|
|                                                              TOTAL | **5.25 h** |
