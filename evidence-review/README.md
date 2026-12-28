# Evidence Review — Interview practice ledger

An AI-assisted MERN portfolio prototype alongside the Python AI Interviewer. The problem: an interview score says little about whether a technical claim is backed by actual evidence. This companion records a question, a claim, specific evidence and a next verification step. It deliberately avoids predicting a candidate's hiring outcome or rewriting interview answers.

## Run locally

Requires Node 24 (tested) and npm. No key, account or external service is required for the demo.

```bash
git clone --branch portfolio/evidence-review-mern https://github.com/superrrCode/ai-interviewer.git
cd ai-interviewer/evidence-review
npm ci
npm test
npm run build
npm start
```

Open http://127.0.0.1:3000. The demo starts with three fictional claims; try adding a supported claim without evidence, then add proof, filter, and remove it. Demo writes are memory-only and reset on restart.

For persistence, start a local MongoDB instance separately, then set `MONGODB_URI` to your local connection string before running `npm start`. For example, Bash: `MONGODB_URI=mongodb://127.0.0.1:27017 npm start`. PowerShell: `$env:MONGODB_URI='mongodb://127.0.0.1:27017'; npm start`. The live MongoDB mode starts with an empty ledger; demo fixtures are not persisted.

## Architecture

React UI → Express JSON API → Node validation → MongoDB collection or in-memory demo. `GET /api/reviews` lists the latest 200 rows and counts explicit review states. `POST` validates known fields and creates a random ID; `DELETE /api/reviews/:id` removes exactly that row. Never accept arbitrary query objects or arbitrary ratings. Limit request size to 16 KB and fields to 1,000 characters. Supported is a human classification, not an automated claim of correctness.

## Verification and limitations

- Six pure validation/summary tests failed against a placeholder before implementation, then passed.
- Seven Node tests passed, including a real HTTP roundtrip through Express: fixture, malformed field, create, read, delete, and not found.
- Vite production build passed; Express served the web entry and compiled JS (HTTP 200 each).
- Actual MongoDB persistence was not tested because no local MongoDB service was available. Browser rendering/user interactions could not be verified because the Chromium executable was unavailable in the test environment.
- No user study, deployment, security audit or real users. This is a local single-user prototype, not a public service. It binds to loopback, has no authentication, and should not be exposed to the internet or used for personal or sensitive interview data.
- All examples are fictional. No employer or candidate data is included.

## Ownership and learning

This initial prototype was generated and tested with AI assistance for the portfolio. Do not claim independent authorship or production usage. A useful personal contribution is to run the demo, add your own synthetic evaluation case, explain the API and MongoDB query design, then implement and test one improvement (e.g., edit a review, export a practice report, or verify persistence after restart). Record what you personally changed in your own commit.

### Why not an LLM?

Evidence assessment is intentionally human-in-the-loop. Deterministic validation makes it possible to reproduce errors and distinguish explicit reviewer evidence from an AI-generated guess. A future interview export could be transformed locally by the user; no integration with the parent application is claimed.
