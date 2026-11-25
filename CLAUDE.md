# CLAUDE.md

After making any changes to Python files, run:

```bash
bash -c "source .venv/bin/activate && ruff check . && ruff format --check ."
```

Fix any issues before considering the task done. To auto-fix:

```bash
bash -c "source .venv/bin/activate && ruff check --fix . && ruff format ."
```
