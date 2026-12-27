# QA methods and evidence rules
- W3C WCAG 2.2: https://www.w3.org/TR/WCAG22/ — reflow, target sizing (24 CSS px AA with exceptions), drag alternatives, focus visibility. 44 CSS px is an internal touch design goal here; never conflate icon glyph and hit target. Maps may require a two-dimensional area; surrounding controls should remain usable.
- W3C i18n: https://www.w3.org/International/quicktips/ — RTL, mixed text, direction and logical layout.
- Playwright: https://playwright.dev/docs/emulation , https://playwright.dev/docs/test-snapshots , https://playwright.dev/docs/accessibility-testing , https://playwright.dev/docs/aria-snapshots , https://playwright.dev/docs/network — cross-browser device emulation, visual baselines, automated and manual accessibility, states and failure simulation.
- ISTQB: https://astqb.org/4-2-black-box-test-techniques/ — partitions, boundary values, decision tables, state transitions.
- NIST: https://www.nist.gov/programs-projects/combinatorial-testing — pairwise/t-way coverage with constraints and explicit denominator.
- OWASP: https://owasp.org/www-project-web-security-testing-guide/ — authorized scoped security and business logic tests; no production destructive testing.
- Core Web Vitals: https://web.dev/vitals/ — distinguish lab observations from field data.
- Component testing: https://storybook.js.org/docs/writing-tests — isolated component states, then integration and end-to-end.
- Stateful/property testing: https://hypothesis.readthedocs.io/en/latest/stateful.html — generate action sequences against a defined model.
Evidence: preserve exact route, browser, viewport, state, steps, observed/expected, severity and private evidence location. Keep source reviews, image observations, synthetic engine tests and live results separate. No blanket pass based on an initial DOM measurement. Prioritize actual component state adapters and readback; use a separate authorized private staging environment for authenticated tests and sensitive reports.
