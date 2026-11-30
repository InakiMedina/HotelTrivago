# E2E / System Tests

BDD system tests with [Playwright](https://playwright.dev) and [playwright-bdd](https://vitalets.github.io/playwright-bdd/).

```bash
cd frontend && npm install && cd ../e2e
npm install
npx playwright install firefox
npm run test:mocked               # UI against a fake backend, no backend needed
npm test                          # everything; backend must be running on :8000
```

Playwright starts the frontend (`npm run dev`) by itself if nothing is running on `:5173`.

- `features/`: Gherkin scenarios, tagged with their test case (`@TC-xxx`) or business rule (`@BR-xx`).
- `steps/`: step definitions. `pages/`: Page Objects (selectors use `data-testid`).
- `@mocked`: runs the real frontend against the fake backend in `mocks/api.js` (built from the DB seed). Remove the tag once the real endpoint exists.
- `@wip`: waits for the real API and is skipped.
- `@fail`: known defect, expected to fail. Remove it once the defect is fixed.
- `API_URL` and `BASE_URL` override the default backend (`http://127.0.0.1:8000`) and frontend (`http://localhost:5173`).
