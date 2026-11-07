# Project guidance

These instructions apply throughout this repository. WHACK is a group hackathon project; prioritise a working demo, understandable code, and easy collaboration.

## Design reference

Use [Matt Pocock's skills](https://github.com/mattpocock/skills) as ongoing engineering context. Consult the relevant source when planning, designing, implementing, or reviewing substantial changes. This reference does not install or automatically invoke those skills. Apply their guidance proportionately to the task and hackathon timeline.

In particular, draw on [codebase-design](https://github.com/mattpocock/skills/blob/main/skills/engineering/codebase-design/SKILL.md):

- Keep module interfaces small and clear; hide complexity inside the implementation.
- Keep related behaviour together so changes stay local.
- Test observable behaviour through the interface callers use.
- Add abstractions when a concrete need justifies them.

Use the broader repository's emphasis on shared terminology, small implementation steps, and fast feedback. Clarify consequential ambiguity before building; use reasonable defaults for routine choices.

## Team workflow

- Establish the demo's core user journey and acceptance criteria before expanding scope.
- Divide work into small, independently reviewable changes. Agree shared data shapes and interfaces before teammates build against them.
- Check existing work before editing and preserve teammates' changes. Flag interface changes and integration dependencies early.
- Keep naming consistent across code, UI, and documentation.
- Prefer the simplest implementation that supports the demo. Record consequential tradeoffs and known limitations briefly.
- Run available checks relevant to each change and exercise the core demo flow after integration. Report what was verified and what remains untested.
- Keep setup instructions, required environment variable names, and demo steps current in README.md as the project develops. Never commit secrets.
- For UI work, use consistent spacing and typography, accessible controls, and clear loading, empty, and error states.

## Agent skills

### Issue tracker

Issues and specs are tracked in GitHub Issues. See `docs/agents/issue-tracker.md`.

### Domain docs

This is a single-context repository using a root `GLOSSARY.md` and `docs/adr/`. See `docs/agents/domain.md`.
