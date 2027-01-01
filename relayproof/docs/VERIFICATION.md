# Verification record — 2027-01-01

## Observed in originating Linux workspace

- `make test`: exit 0. Native C and C++ built with warnings as errors; Node stripped TypeScript syntax and accepted both emitted JS files with `node --check`. All **22 unit tests** passed (14 execution-control tests, 8 release-safety tests). The latter cover safe results, all six single defects, combined defects, isolation, deterministic seeds, timeout-after-commit, CLI exit status and independent Java reconciliation.
- `python3 -m scripts.release_benchmark`: exit 0. See [release-benchmark.json](release-benchmark.json) for complete counts: 960 comparison pairs / 1,920 isolated version runs, 20 deterministic seeds. Six deliberate single-defect variants plus their combined variant blocked on every seed; safe candidate allowed on every seed. This is a narrow synthetic mutation suite; it is not general precision, recall or production evidence.
- `python3 -m scripts.http_smoke`: exit 0. Real local TCP HTTP requests exercised both sets of web assets, approval, lease/execute, native trace inspection, six regression blocks, the Java audit, and a safe release allowed.
- Java source-file launcher with OpenJDK 21: successfully executed the independent audit from Python. Baseline records reconciled and had no violations; the intentionally defective candidates had violations.
- Earlier `python3 -m scripts.benchmark`: exit 0; see [benchmark.json](benchmark.json). 200 synthetic execution cases, eight Python worker threads, 280 execution attempts, 120 done, 40 denied, 40 dead, 1,120 trace events, zero duplicate effects. Simulated time was advanced; elapsed duration is not a production SLA.

## Unverified or blocked

- Go source and tests are included, but the actual Go toolchain was not available locally. Run CI or Go 1.22+ before claiming compilation or testing.
- TypeScript syntax stripping and emitted JS syntax verified; no static `tsc` typecheck ran locally. Use `npm run typecheck` after installing dev dependencies.
- Playwright UI smoke attempted, but the installed Chromium wrapper points to a missing executable. The browser smoke script checks release selection, JSON export, responsive width and the execution console; actual browser interactions and visual layout are not verified.
- Docker/Compose configuration exists, but container build/run unverified. Java audit requires JDK 21 and is not enabled in the default Python container. Hosted CI execution is separate from local results.
- No real LLM provider or real external tool was exercised. The mock HTTP model adapter is tested. No real customer data or payments.
- Release fixtures model six specific classes of failures, with sequential competing orders (not genuinely concurrent distributed inventory races). No production deployment, users, performance guarantee or customer adoption.

## Reproduce

From the project folder: `make test && python3 -m scripts.release_benchmark && python3 -m scripts.http_smoke` (JDK 21 required for Java HTTP smoke). The supplied CI configuration additionally runs static TypeScript checking, Go tests, and Playwright on a provisioned runner.

## Hosted follow-up

[GitHub Actions, commit ad93b278](https://github.com/superrrCode/ai-interviewer/actions/runs/53159143170), completed successfully: both dedicated RelayProof jobs passed, including TypeScript's full static typecheck, Go's race-enabled tests and build, Java reconciliation, the Python/native suite, both synthetic benchmarks, HTTP smoke, and actual Chromium interactions for both consoles (including JSON report download and mobile-width checks). These hosted checks address the tooling limitations of the local workspace. Docker build/run and real external providers remain unverified.
