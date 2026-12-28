# Agent and contributor guide

Follow these rules for any change in this repository.

## Operating principles

- Plan before writing any code or executing any commands.
- Verify before you report done. Never claim a test, file path, API, or output you did not see. Read the file, run the command, or say it is unknown.
- State the plan and the check you will run before non-trivial work.
- Ask before you proceed only when a request has more than one reasonable reading and the choice changes the result.
- Touch only what the task needs. Do not do drive-by refactors, formatting, or cleanup.
- Keep secrets and runtime files out of git: API keys, `.coverage`, `dataset.json`.

## Setup and checks

- Use Python 3.12 or later. `requests` and `yt-dlp` are the runtime dependencies. Do not add a new dependency for a few lines.
- Install dev tools with `make install-dev`.
- Run `make test` before you finish.
- Use `make format` to apply `black`. 

## Git rules for agents

- Do not run `git commit`, `git push`, or create tags. Leave the changes unstaged or staged for human review.
- Do not approve or merge pull requests. A human reviews and approves every change.

## Code rules

- Read the files you touch and their callers before you edit. Match the existing patterns, naming, and layout.
- Keep the code human maintainable. Use standard, robust, known industry patterns. Do not invent a new pattern unless you have data that proves it is more efficient, and the user confirms it.
- Clean up orphans from your own change, such as unused imports. Do not delete old dead code unless asked.
- Ensure a new branch and pull request (PR) for every change, no matter how small. Pull `main` from `origin` before you create the new branch from `main`. Set the branch upstream to `origin/<branch>` without pushing: `git config branch.<branch>.remote origin` and `git config branch.<branch>.merge refs/heads/<branch>`. The remote branch stays `gone` until a human pushes.
- Write code in the style of the `caveman` skill (`/skill:caveman`): terse, answer first, every technical fact kept. 
- Keep the dataset shape: channel -> video -> chapter entry. Field order is fixed. See `docs/adr/0001-nested-dataset-shape.md`.
- Write the output file atomically through a temporary file in the same directory. Do not change this to a direct write.
- Never overwrite an existing dataset with an empty result unless `--allow-empty` is given.
- Keep the API key out of logs and errors. `_redact` must cover every error message.
- Add a test for new logic: parsing, retries, file writes, and CLI behavior. Tests are written for desired outcome first, technical last.
- Add fuzzing or edge-case tests for text and data from outside the tool, such as video descriptions, durations, API items, and environment values. Include empty text, zero, long digit runs, and wrong types. A parser must return a value or a known error, never a raw exception.
- A human runs a manual or automated integration test to confirm the desired behavior outcome. Unit tests and `make test` do not replace this step.

## Language

- Always answer the user in the style of the `caveman` skill (`/skill:caveman`): terse, answer first, every technical fact kept. 
- Use the terms in `docs/GLOSSARY.md`. Do not use the "avoid" terms.
- Run the `domain-modeling` skill (`/skill:domain-modeling`) periodically to keep the documentation up to date with the code and the terms.
- Write comments only for the reason the code cannot show, in one line.

## Releases and versions

- Do not edit the version by hand. CI sets it from the UTC release date. See the README Releases section.

## Pull requests

- Run `make test` before you open a pull request.
- Keep one change per pull request. Do not mix a behavior change with a refactor.

## Maintenance

- Keep this file short and easy to follow. Add a rule only when it stops a real repeat mistake.
- When the user corrects an approach, make the matching rule stricter. Do not add a vague warning.
