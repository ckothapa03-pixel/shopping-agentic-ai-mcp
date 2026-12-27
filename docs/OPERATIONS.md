# Operations
Fresh clones can run tools/setup_demo.py to generate an isolated synthetic catalog. It never overwrites existing data.

Use run_local.py and npm start in separate terminals. The local DB marker and
explicit paths prevent accidental access to the original database.
The installer checks exact source checksums, refuses conflicting local changes,
copies prior source and databases into dated backup directories outside the
project root, replaces only manifest entries, and validates the schema. No
database writes or migration are required for 0.4.0. Do not delete backups to
make Explorer look clean; .vscode/settings.json hides generated files and old
backup folders. Use tools/check_local.py for read-only schema validation.

Configuration: deploy/.env remains local. The launcher copies the legacy backend/.env once when needed. Set Gemini key/model and the TLS SMTP
settings if necessary; approved quotas and costs are controlled by the user.
No keys are included in the upgrade. The live service availability and actual
mailbox receipt must be checked locally.

## Browser regression checks
Use a disposable fresh-clone synthetic catalog created with `tools/setup_demo.py`.
With both servers running, install Playwright and a Chromium browser in the test environment,
set `SHOPWISE_DISPOSABLE_FIXTURE=1`, and run `python e2e/test_reviews_coupons.py`.
It registers a test account, adds a cart item and tests coupon review without placing an order.
Never point this test at a real shopping or account database.
