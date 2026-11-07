# Domain docs

Engineering skills should read the following documentation before exploring relevant code:

- `GLOSSARY.md` at the repository root, when it exists.
- Relevant ADRs under `docs/adr/`, when they exist.

If these files do not exist, proceed silently. The domain-modeling skill creates them when terminology or architectural decisions need to be recorded.

## Layout

This is a single-context repository:

```text
/
├── GLOSSARY.md
├── docs/adr/
└── src/
```

Use terminology defined in the glossary when naming domain concepts in issues, proposals, and tests. If a needed concept is not defined, note the gap for domain modeling. If a proposed change conflicts with an ADR, surface the conflict explicitly rather than silently overriding it.
