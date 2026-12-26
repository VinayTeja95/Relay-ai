# Relay

Read PROJECT_SPEC.md (the contract) and PROGRESS.md (current state) before changing anything.

- Synthetic data only. No real accounts, no employer credentials, no sending of anything.
- Ask before adding a dependency, making a paid API call, committing or pushing.
- Rules go in `backend/app/services/`; routes stay thin; providers never touch the database.
- Never edit an existing entry in `MIGRATIONS` in `backend/app/db.py`; append a new one.
- Commands are in README.md. Node may be project-local: `export PATH="$PWD/.tools/node/bin:$PATH"`.
