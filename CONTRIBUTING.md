# Contributing

Use the locked Python 3.12 and Node 24 environment in README.md. Keep audit logic independent of transport and rendering. For each new check define inputs, denominator, evidence reference, decision rule, uncertainty, limitations, missing-input behavior and a useful follow-up. Add a trusted numeric reference and a held-out acceptance case.

Before submitting, run the build and validation commands in docs/TESTING_STRATEGY.md. Review changes to both clients, the privacy boundary and the methodology. Avoid committing secrets, files from clients, service databases, bundles or caches. Preserve upstream notices.

Update Python locks using uv pip compile requirements.in -o requirements.lock and uv pip compile requirements-dev.in -c requirements.lock -o dev.lock with Python 3.12. Use npm install in the relevant app to intentionally update npm lockfiles. Revalidate a clean installation after every change.


For a full validation run use validation.lock. Keep the platform-specific CPython 3.12 Windows markers when regenerating the original locks. Verify a native installation on both CI runners. Recheck external reference results before changing validation dependencies or scientific thresholds. Keep independent acceptance cases separate from generator calibration.
