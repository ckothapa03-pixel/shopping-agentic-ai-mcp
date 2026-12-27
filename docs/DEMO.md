# Shopwise portfolio walkthrough

Use the existing local Shopwise installation or a fresh synthetic demo clone.
Do not use real customer credentials or place real purchases during demonstrations.

1. **Catalog:** search for mouse or router, filter by budget and rating, compare
   two products. Open a product to view specifications and reviews.
2. **Commerce:** add items, adjust quantities, save a wishlist, register a fresh
   demo account, add an address, apply an active demo coupon, review checkout
   and confirm a cash-on-delivery test order in the synthetic database.
3. **Account:** sign in and sign out. Password login is local. To test OTP and
   password reset, configure SMTP in the ignored deploy/.env and use an email
   address you control. Check receipt, invalid/expired code rejection and successful
   reset. Never paste credentials or OTPs into the chatbot.
4. **AI assistant:** configure Gemini in deploy/.env and try “Gaming mouse under
   ₹2,000” and “Kitchen products under ₹2,000”. The former should only show
   relevant existing products within budget. The latter should not show unrelated
   cards when there is no matching category. A combined request for gaming mice and kitchen products must report the two constraints independently, displaying only valid available products. Open a result and add it to cart.
   These checks call the configured provider; the user controls provider usage.
5. **Mobile:** use the browser responsive inspector at 375px and 320px. Check
   header navigation, catalog cards, checkout and assistant controls.

## Architecture talking points
Angular handles interaction, not business rules. FastAPI validates requests and
enforces account ownership. MCP exposes public catalog/policy tools only; the
application validates the returned recommendation IDs and reloads catalog data.
SQLite stores commerce records and separate authentication data. OTP, session
and checkout transactions are handled server-side. Real provider credentials
and customer data are excluded from Git.

## Verification boundaries
Automated tests use synthetic fixtures and mocked providers. Actual email delivery
and model availability require a locally configured account. This is a local
portfolio application, not a live storefront.
