# Rules

- Add regression tests for fixed bugs and keep all existing tests passing.
- Handle errors and edge cases that can affect kernel data.
- Keep code and tests consistent with the surrounding project style.
- Keep comments concise, specific, and consistent with nearby code.
- Keep startup fast and changes minimal.
- Preserve documented behavior and the existing project style.
- Preserve the selected shell interpreter when the utility runs from an isolated install.
- Python kernel management: prioritize correctness in this command-line utility.
- Python kernels are the only kernels this utility may remove or replace.
- Verify changes with the project checks.

## Workflow

- Before non-trivial work, create a checkpoint plan and show it to the user.
- Execute the plan in order and mark completed checkpoints with `[x]` in progress updates.
- Strike through completed checkpoints with `~~` so progress remains easy to scan.
- Report the current checkpoint and status before each step, then update the checklist when it completes.
- Revisit the plan when new findings change the scope or priority.

## Checks
- Run `tox` to execute the configured test environments.
- Run focused tests before the full suite when debugging a change.
- Run `tox -e lint` to execute the configured lint checks.
- Run `black *.py` to apply the project formatting.
- Run `isort --profile black *.py` to sort imports.
- Keep commits atomic and include only the files requested by the user.
