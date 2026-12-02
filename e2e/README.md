# E2E / System Tests

BDD system tests with [Playwright](https://playwright.dev) and [playwright-bdd](https://vitalets.github.io/playwright-bdd/).

```bash
cd frontend && npm install && cd ../e2e
npm install
npx playwright install firefox
npm test                          # backend must be running on :8000 with the seed loaded
```

Start the backend with `docker compose up` (it loads the seed on first start). Playwright starts the frontend (`npm run dev`) by itself if nothing is running on `:5173`.

Or run everything in Docker (no local Node needed). The report is saved in `e2e/playwright-report/`.

```bash
docker compose run --rm --build e2e
```

- `features/`: Gherkin scenarios, tagged with their test case (`@TC-xxx`) or business rule (`@BR-xx`).
- `steps/`: step definitions. `pages/`: Page Objects (selectors use `data-testid`).
- `@wip`: not automated yet and skipped.
- `@fail`: known defect, expected to fail. Remove it once the defect is fixed.
- `API_URL` and `BASE_URL` override the default backend (`http://127.0.0.1:8000`) and frontend (`http://localhost:5173`).
