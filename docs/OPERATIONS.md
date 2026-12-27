# Operations
Fresh clones can run scripts/setup_demo.py to generate an isolated synthetic catalog. It never overwrites existing data.

Use run_local.py and npm start in separate terminals. The local DB marker and
explicit paths prevent accidental access to the original database.
The installer checks exact source checksums, refuses conflicting local changes,
copies prior source and databases into dated backup directories outside the
project root, replaces only manifest entries, and validates the schema. No
database writes or migration are required for 0.4.0. Do not delete backups to
make Explorer look clean; .vscode/settings.json hides generated files and old
backup folders. Use scripts/check_local.py for read-only schema validation.

Configuration: backend/.env remains local. Set Gemini key/model and the TLS SMTP
settings if necessary; approved quotas and costs are controlled by the user.
No keys are included in the upgrade. The live service availability and actual
mailbox receipt must be checked locally.
