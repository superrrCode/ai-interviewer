# Interview rehearsal — explain the prototype using your own observations

1. **What failure does RelayProof solve?** Walk through the actual credit approval scenario, then the crash after effect and before acknowledgment. Explain why an agent output is only a proposal.
2. **Why SQLite?** WAL allows concurrent reads and serialized writes; this local prototype has one database, not multi-node availability. Show the unique key in effects and BEGIN IMMEDIATE.
3. **How do stale workers fail safely?** Expiration plus a random lease token invalidates earlier work; transaction commits effect and event together. The native inspector sees one effect per case.
4. **What does the 200-case benchmark establish?** It verified expected terminal states and absence of duplicated simulated effects under a defined synthetic workload with eight Python threads. It says nothing about real API side effects, real model quality or production uptime.
5. **Why C and C++?** The C checksum routine is used by Python when exporting; the C++ command checks each streaming record and reports invalid sequences/checksums and repeated effect IDs. CRC is not a secure audit signature.
6. **Why Go?** An independent worker can scale polling with goroutines against the HTTP contract. The provided source must be compiled and tested on a proper Go distribution before claiming implementation expertise.
7. **Where can the AI fail?** An arbitrary proposal is possible. The deterministic allowlist and review gate limit the allowed action surface. The mock provider test proposes an unauthorized transfer, which is denied. Test a real model separately.
8. **What would you change with a real customer?** Find a workflow owner and use approved synthetic/test data, learn the provider's idempotency contract, use auth and audit signing, track failure and resolution rates, and get feedback before adding more infrastructure.

Practice: explain each invariant, find its test file, run it, deliberately break the constraint in a local copy, and observe the failing test. Never claim Go, Docker, deployment, users or live model results before verifying those claims.

## Release-safety interview walkthrough

1. Start the server and open `/release`. Run the safe candidate, then select "Retry ignores refund idempotency." Explain why the first delivery commits before the response is lost and how the second delivery changes or preserves the ledger.
2. Explain why comparing only HTTP status or identical text cannot test correctness. Identify the independent expected stock/refund counts and compare the two isolated states.
3. Enable Java audit. Explain why the Java reconciler replays effect facts rather than reusing the Python policy function. The C++ inspector independently flags repeated logical operation IDs; CRC is transmission integrity, **not a signature**.
4. Run the CLI against a candidate with a defect and inspect its process exit code. Show how a pipeline can gate a release based on that result.
5. Explain the 960 comparisons as a controlled mutation benchmark, not a claim about real traffic or unknown defect recall. State the limitations: fixed fixture classes, no real providers or production deployment, no genuinely concurrent stock race.
6. Make a change yourself: add a seventh fixture for multiple valid partial refunds with distinct keys, including an explicit expected state and an automated test. Run the suite and be ready to explain how it works.
