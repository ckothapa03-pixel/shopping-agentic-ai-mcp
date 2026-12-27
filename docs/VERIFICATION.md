# Milestone 04 verification
Local development release; no actual customer data, no live Gemini/SMTP calls.
- 77 backend tests passed with pinned optional AI SDKs. Existing commerce tests,
  real MCP subprocess catalog retrieval (mocked model), eight added
  recommendation regression tests (no-match, broad search, budget/stock/ID
  filtering, ordering, comparison, old-history presentation, malformed reply).
- Angular production build succeeded.
- Chromium end-to-end: guest cart and wishlist, account merge, email verification,
  OTP login, registration/password login, OTP reset, catalog search/filter and
  product detail, compare, cart quantity, addresses, COD checkout, orders/cancel,
  profile/logout, responsive widths 375/390/768/1440; assistant card followed by
  its own reason, no extra cards after no-match question, persistent history,
  clear, mobile fitting. SMTP and AI responses mocked. Initial browser OTP route
  timing race in the test was corrected by waiting for the new page heading; the
  subsequent full run passed.
- Real provider behavior with the new structured response still needs user
  acceptance; this release does not claim production readiness.
- Installer rehearsal against a fully installed Milestone 03 fixture: 160 source
  changes, old source paths removed, second run made no changes, both databases
  byte-for-byte unchanged, existing media and .env verified unchanged. Read-only
  schema check passed after relocation.
