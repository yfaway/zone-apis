---
name: project-unit-tests
description: Discover, select, and run this repository's Python unittest suite with the correct naming pattern and import path.
---

# Project test workflow

Use Python's built-in `unittest` runner for tests in this repository. Test files use the `*_test.py` naming convention, so default unittest discovery (`test*.py`) finds no tests. `pytest` is not a project dependency.

Run commands from the repository root.

## Run the full suite

```bash
timeout 180s env PYTHONPATH=src:tests ./bin/python -m unittest discover -s tests/zone_api_test -p '*_test.py' -v
```

This discovery command includes the nested `core` and `core/actions` tests. The `PYTHONPATH` entries make both the application package and test helpers importable. The bounded run prevents a stalled network-dependent test from hanging indefinitely.

## Run a focused test

Use the same interpreter and import path, followed by the dotted module or test name:

```bash
env PYTHONPATH=src:tests ./bin/python -m unittest zone_api_test.environment_canada_test -v
```

For one test method, append its class and method, for example:

```bash
env PYTHONPATH=src:tests ./bin/python -m unittest zone_api_test.environment_canada_test.EnvCanadaTest.testHttpRequests_useConfiguredTimeout -v
```

## Test characteristics

The suite uses `unittest.TestCase`. Some Environment Canada tests are live integration checks and make external HTTP requests; preserve that intent when changing them. Those requests use `ENV_CANADA_REQUEST_TIMEOUT_SECONDS`. Prefer the focused mocked timeout test when validating request arguments, and use the bounded full-suite command for the entire suite.
