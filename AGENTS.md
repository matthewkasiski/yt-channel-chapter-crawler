# Agent and contributor guide

Follow these rules for any change in this repository.

## Setup and checks

- Use Python 3.12 or later. `requests` is the only runtime dependency. Do not add a new dependency for a few lines.
- Install dev tools with `make install-dev`.
- Run `make test` before you finish.
- Use `make format` to apply `black`. 

## Git rules for agents

- Do not run `git commit`, `git push`, or create tags. Leave the changes unstaged or staged for human review.
- Do not approve or merge pull requests. A human reviews and approves every change.

## Code rules

- Keep the code human maintainable. Use standard, robust, known industry patterns. Do not invent a new pattern unless you have data that proves it is more efficient, and the user confirms it.
- Ensure a new branch and pull request (PR) for every change, no matter how small.
- Write code in the style of the `caveman` skill (`/skill:caveman`): terse, answer first, every technical fact kept. 
- Keep the dataset shape: channel -> video -> chapter entry. Field order is fixed. See `docs/adr/0001-nested-dataset-shape.md`.
- Write the output file atomically through a temporary file in the same directory. Do not change this to a direct write.
- Never overwrite an existing dataset with an empty result unless `--allow-empty` is given.
- Keep the API key out of logs and errors. `_redact` must cover every error message.
- Add a test for new logic: parsing, retries, file writes, and CLI behavior. Tests are written for desired outcome first, technical last.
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
