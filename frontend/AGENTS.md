# Frontend agent guide

This directory contains the Scoutly football scouting demo: a Next.js App Router application using React, TypeScript, and Tailwind CSS.

## Before changing code

Read [app/page.tsx](./app/page.tsx), [lib/api.ts](./lib/api.ts), and [README.md](../README.md) before changing the user journey or data contract. Keep the current demo flow working:

1. Select a club.
2. Create a recruitment brief.
3. Review ranked recommendations.
4. Open a player profile and scouting report.
5. Add players to comparison.

## Project conventions

- Keep domain types and mock API functions in `lib/api.ts` until a dedicated module is justified.
- Treat `Player`, `PlayerStats`, `Position`, and `RecruitmentRequest` as the frontend/backend contract.
- Keep measured statistics separate from generated scouting opinions.
- AI reports may only use values supplied in the player and recruitment request payloads. Do not invent statistics, achievements, clubs, or market values.
- Use Tailwind utility classes and the existing design tokens in `app/globals.css`.
- Preserve the Scoutly visual language: paper background, forest green primary color, lime accent, rounded cards, and compact data-dense layouts.
- Keep controls keyboard accessible with semantic labels, visible focus states, and clear modal close actions.
- Include loading, empty, and error states when adding asynchronous behavior.
- Keep mock mode explicit in the UI. Do not label local fixtures as live backend data.

## API integration

Current functions in `lib/api.ts` are deterministic mock implementations:

- `fetchRecommendations(request)` filters the local player fixtures.
- `generateScoutingReport(player, request)` creates a data-grounded mock report.
- `formatMoney(value)` formats estimated values for display.

When connecting FastAPI, preserve the typed function boundary and replace the implementation rather than spreading `fetch()` calls through components. Use `NEXT_PUBLIC_API_URL` for the backend base URL and keep secrets server-side.

Expected future endpoints:

```text
GET  /clubs
POST /recruitment/recommendations
GET  /players/{id}
POST /scouting-reports
```

## Current implementation boundary

The current prototype is a single-page client view with in-page dashboard, recruitment, comparison, and profile states. Do not assume that `/recruitment`, `/compare`, or `/players/[id]` routes exist yet; add them deliberately if implementing the planned navigation milestone.

The current mock position union is limited to the fixtures in `lib/api.ts`. Expanding position support requires updating the union, form options, fixtures, and recommendation behavior together.

## Validation

Run commands from this directory:

```powershell
npm install
npm run lint
npm run build
```

Do not commit `node_modules/`, `.next/`, local environment files, or debug logs. They are ignored by the repository `.gitignore`.

Before handing off frontend work, report:

- files changed;
- user flow exercised;
- `npm run lint` result;
- `npm run build` result;
- any remaining mock/backend limitations.
