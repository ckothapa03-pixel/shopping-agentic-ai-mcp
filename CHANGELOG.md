# Changelog
## 0.4.1
- Normalize chatbot budget whitespace and bound regex whitespace matches to prevent
  excessive backtracking.
- Use the per-password random salt as a non-secret credential version instead of
  rehashing password material; password hashing remains PBKDF2-HMAC-SHA256.
  Existing sessions and pending email verification/login codes must be renewed.
- Add regression coverage for whitespace-heavy budgets and credential rotation.
## 0.4.0
- Public-clone setup can generate a synthetic catalog locally without uploading private data.
- Domain-oriented source folders and separated API routers; removed unused legacy CLI.
- Structured recommendation selection validated against retrieved records, stated
  maximum budget, topical relevance and availability. Maximum five product cards.
- Separate product-specific explanation under each card; no raw catalog dump.
- Existing conversation data preserved; previous raw catalog dumps and unverified
  old cards suppressed in the new presentation.
- Safe manifest-based source relocation with private backup, no database migration.
## 0.3.0
Gemini/MCP assistant, email verification and OTP login, guest cart/wishlist merge,
order snapshots and local provider configuration.
## 0.2.0
Angular storefront and retail UI.
## 0.1.0
FastAPI commerce API and isolated local databases.
