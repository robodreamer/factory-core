# Prompt: Create a Project Verification Guide

Use this to give a repository a written guide that teaches any coding agent how to run the project, exercise it the way a user or caller would, and collect evidence that a change works. Run it once per repository, or when the repository has no scripted way to prove behavior. Inspired by the verification-skill idea in pstack (MIT, https://github.com/cursor/plugins/tree/main/pstack); this version is written for factory-core and does not depend on pstack.

## Output location

Write the guide to `.factory/verification.md` in the target repository, with the feature map in the same file. `.factory/` is provider-neutral: any agent can read it, and it does not depend on a particular agent's folder. Link it from the repository's adapter `AGENTS.md` (see "Verification guide" there).

## Inputs
- The target repository, its adapter `AGENTS.md` (repo map, quick commands, CI parity table, definition of done) and any local context file.
- `review/evidence-bundle.md`.

## Steps

1. **Learn the repository from its files, not from questions.** Answer from the code, docs and CI where you can, and ask the owner only what you cannot observe:
   - **Surface:** what a user or caller touches: a library API, a command-line tool, a service endpoint, a simulation, a UI. A repository can have several; name the main one and list the rest.
   - **Start:** how the project builds and runs from a clean checkout, using the repository's own documented commands.
   - **Drive:** how an agent can exercise it without a human: existing tests, example scripts, a CLI, HTTP calls, a simulation harness.
   - **Observe:** what evidence can be captured: test output, logs, exit codes, plots, screenshots, saved outputs, numeric results.
   - **Isolate:** whether two runs can happen side by side without interfering (ports, output folders, caches). If not, say so.
   If the checkout does not build or run as it is, fix that first or report it precisely. A guide written against a broken base teaches wrong steps.
2. **Write the guide** with these sections, each based on what step 1 found, with real commands and paths from this repository:
   - **Setup and launch:** the exact commands, and how to tell the project is ready.
   - **Health check:** one read-only command that answers "is this checkout worth testing?" (builds, right version, dependencies present).
   - **Drive:** how to exercise each kind of behavior, preferring stable entry points (public API, commands, routes) over fragile ones.
   - **Evidence:** what to capture for proof and where to save it. Exercise the real user or caller path, capture the action and the resulting state, and check side effects.
   - **Cleanup:** how to remove what a run created. Never delete the evidence.
   - **Limits:** what cannot be verified here (hardware, long runs, external services), which belongs under `Not verified` in the Evidence Bundle.
3. **Seed the feature map.** Add a table of the main user-facing or caller-facing features. For each: what it does, how to reach it, how to exercise it, and what proves it works. Start with the most important three to five.
4. **Prove the guide works.** Follow it end to end once: set up, health check, exercise one mapped feature, capture evidence, clean up. Confirm the evidence still exists after cleanup. Fix the guide where a step was wrong or missing.
5. **Link it.** Add the guide to the adapter's repo map or "Verification guide" section if it is not linked yet. Keep the adapter thin: the link only, not a copy.
6. **Open a PR** with the guide and an Evidence Bundle that shows the end-to-end proof run. Point to `prompts/maintain-verification-guide.md` for keeping it current.

## Rules
- Commands in the guide must be the repository's real commands, not placeholders.
- The guide describes how to verify; it does not loosen any gate.
- Keep it generic: no local paths outside the repository, credentials or company details.
