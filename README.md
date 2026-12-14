# Code Execution and Evaluation Engine

A backend that runs submitted Java and Python code inside Docker containers and evaluates the output against test cases.

> **Status: work in progress.** Some modules are still incomplete.

## Why containers

Submitted code is untrusted. It can loop forever, exhaust memory or try to access the host. Running each submission in a container separates it from the host and makes it possible to limit and clean up what it uses. Containers share the host kernel, so they reduce risk but do not remove it.

## How a submission flows

1. The code and its language are received.
2. The matching language module prepares the compile and run steps.
3. The sandbox runs the code in a Docker container.
4. Timeouts, out-of-memory kills and system errors are detected.
5. The evaluator compares the output with the expected output.

## Project structure

```
backend/
├── execution/     # engine, Docker sandbox, resource limits, scheduler
├── languages/     # base interface, Java, Python, language registry
├── evaluation/    # output comparator and evaluator
├── routes/        # API routes
├── run.py
└── test_run.py
```

## Requirements

- Docker, installed and running
- [uv](https://docs.astral.sh/uv/)
- The Python version listed in `.python-version`

## Setup

From the `backend` folder:

```bash
uv sync
uv run python run.py
```

## Roadmap

- Complete the remaining modules
- Add tests for wrong answers, compile errors, infinite loops and memory limits
- Review container isolation (network, CPU, memory, process count, user)
- Distribute execution across multiple workers