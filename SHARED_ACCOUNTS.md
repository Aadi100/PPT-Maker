# One Radixyn account across tools

The slide maker uses the same shared account code as the summarizer: `app/shared/accounts.py` is an unchanged
copy of `radixyn-summarizer/app/accounts.py` (its spec is in `radixyn-summarizer/SHARED_ACCOUNTS.md`).

- **Same database and secret:** set `RADIXYN_MONGODB_URI`, `RADIXYN_ACCOUNTS_DB` (a MongoDB database name) and
  `RADIXYN_SECRET` to the same values in every tool. The tools must all be on the MongoDB version of `app/shared`.
- **One sign-in:** the `rdx_token` cookie (set on `RADIXYN_COOKIE_DOMAIN`, for example `.radixyn.com`) signs
  the user in everywhere. API keys start with `rdx_` and work in every tool (`Authorization: Bearer rdx_...`).
- **Plans:** `free`, `pro`, `max` everywhere. The slide maker's limits are in `app/shared/plans.py` and its usage is
  metered under the tool name `slides` (metrics `decks`, `ai_calls`, `ai_cost`).
- **Payments:** Paddle (`/billing/paddle`) and Gumroad Ping (`/billing/gumroad/<secret>`) write the plan to the
  shared users table, so only one tool needs to receive them.
- **Slide maker only:** guests (try before signing up, cookie `rs_guest`) and the brand kit live in the slide
  maker's own database. Signing up or logging in moves a guest's decks to the account.
- **Keeping in step:** if `accounts.py` changes in one tool, copy it to the others.
