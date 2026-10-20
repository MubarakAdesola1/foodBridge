# FoodBridge Ilorin: Phased Implementation Plan

**Document Version:** 1.0.0  
**Methodology:** Incremental, Test-Driven & Verifiable Milestones  
**Target Developer Experience:** Solo Developer (Intermediate Python) + AI Technical Partner  

---

## 1. Overview & Development Philosophy

To ensure reliable, maintainable code without overwhelming the developer, implementation is divided into **9 distinct, sequential phases (Phase 0 to Phase 8)**.

Each phase has:
1. **Clear Objectives:** Specific features to be built.
2. **Deliverables:** Files, models, services, views, and templates created.
3. **Verification Criteria:** Step-by-step automated and manual verification checks that must pass before advancing to the next phase.

```mermaid
flowchart LR
    P0["Phase 0\nFoundation & Setup"] --> P1["Phase 1\nAccounts & Roles"]
    P1 --> P2["Phase 2\nListings & Photos"]
    P2 --> P3["Phase 3\nSearch & Discovery"]
    P3 --> P4["Phase 4\nAtomic Reservations"]
    P4 --> P5["Phase 5\nHandshake & Dashboards"]
    P5 --> P6["Phase 6\nModeration & Safety"]
    P6 --> P7["Phase 7\nImpact Analytics"]
    P7 --> P8["Phase 8\nHardening & Deploy Prep"]
```

---

## 2. Phase-by-Phase Implementation Roadmap

### Phase 0: Project Setup, Environment & Foundation
- **Goal:** Establish a pristine, repeatable project structure with virtual environment, modular settings, and base layout.
- **Tasks:**
  - Initialize virtual environment (`venv`) with Python 3.12.
  - Configure dependencies: `django>=5.0,<5.2`, `psycopg2-binary`, `pillow`, `python-dotenv`, `dj-database-url`.
  - Create project layout with decoupled `apps/` directory and modular settings (`base.py`, `local.py`, `production.py`).
  - Configure SQLite for local development zero-friction setup and PostgreSQL connection parameters via `.env`.
  - Build responsive base template (`base.html`) with mobile navigation bar, flash messages framework, and footer with legal/food safety disclaimers.
- **Verification Gate:**
  - `python manage.py check` passes with zero errors.
  - Homepage loads cleanly on mobile and desktop viewports.

---

### Phase 1: Authentication, Profiles & User Roles (`apps/accounts`)
- **Goal:** Implement secure authentication with email login, phone numbers, and distinct user roles.
- **Tasks:**
  - Build `CustomUser` model inheriting `AbstractUser` with email as `USERNAME_FIELD`.
  - Add role choices: `DONOR_SELLER`, `RECIPIENT_BUYER`, `CHARITY_NGO`.
  - Add primary Ilorin neighborhood selection (Tanke, Fate, GRA, Mandate, Ipata, etc.).
  - Build `UserProfile` for business/organization metadata.
  - Create registration, login, logout, and profile editing views and forms.
  - Write automated tests for user creation, login validation, and invalid phone number handling.
- **Verification Gate:**
  - Run `python manage.py test apps.accounts` — 100% pass rate.
  - Manual test: Register as a Bakery in Fate, register as a Student in Tanke.

---

### Phase 2: Food Listings & Media Management (`apps/listings`)
- **Goal:** Enable donors to publish surplus listings with photos, condition ratings, and explicit units.
- **Tasks:**
  - Build `FoodCategory`, `FoodListing`, and `ListingImage` models with strict database constraints (`available_quantity >= 0`, `collection_end > collection_start`).
  - Implement Pillow image processing: strip EXIF metadata, resize to max $1000\times1000$, compress JPEG.
  - Build listing creation form with conditional pricing logic (`DONATION` forces ₦0.00; `DISCOUNTED_SALE` validates discount).
  - Create listing details view with prominent food condition rating and safety disclaimers.
  - Enforce server-side permissions: only the listing owner can edit or withdraw a listing.
  - Write automated tests for listing creation, pricing validators, and unauthorized edit attempts.
- **Verification Gate:**
  - Run `python manage.py test apps.listings` — 100% pass rate.
  - Manual test: Create a listing for 10 loaves of bread, upload photo, confirm image is compressed.

---

### Phase 3: Search, Filtering & Food Discovery (`apps/listings` & `apps/core`)
- **Goal:** Allow recipients to quickly discover available surplus food near their neighborhood.
- **Tasks:**
  - Build public feed displaying only `ACTIVE` listings with `available_quantity > 0` and future collection deadlines.
  - Add multi-parameter filtering:
    - By category (Bakery, Cooked Meals, Farm Produce, etc.)
    - By listing type (Free Donation vs. Discounted Sale)
    - By Ilorin neighborhood (Tanke, Fate, Mandate, etc.)
  - Add text search indexing title, description, and landmarks.
  - Add countdown badge: "Ends in X hours" / "Ending soon".
  - Write automated tests for filter combinations and expired listing exclusion.
- **Verification Gate:**
  - Run discovery test suite — ensure expired or empty listings never appear in the feed.

---

### Phase 4: Atomic Reservations & Concurrency Engine (`apps/reservations`)
- **Goal:** Guarantee data integrity and prevent over-booking under concurrent traffic.
- **Tasks:**
  - Create `Reservation` model linking listing, recipient, reserved quantity, and status.
  - Build `apps.reservations.services.create_reservation()`:
    - Uses `transaction.atomic()` and `select_for_update()`.
    - Decrements `available_quantity`.
    - Automatically updates listing status to `FULLY_RESERVED` when quantity hits 0.
    - Generates 6-character alphanumeric Verification Code (`FB-XXXX`).
  - Prevent self-reservation (donor reserving their own items).
  - Write automated tests, including a multi-threaded concurrency simulation test verifying that two simultaneous reservations for the final unit cannot double-book.
- **Verification Gate:**
  - Run concurrency test suite — zero over-reservations allowed.

---

### Phase 5: Collection Handshake, Dashboards & Lifecycle (`apps/reservations`)
- **Goal:** Provide donor and recipient dashboards to track, verify, and cancel pickups.
- **Tasks:**
  - Recipient Dashboard: view active bookings, collection countdown, unlock donor phone/full address, cancel reservation.
  - Donor Dashboard: view pending pickups, verify recipient's 6-character code, mark transaction `COMPLETED`.
  - Cancellation service: atomically restores reserved quantity back to listing and re-opens listing if it was `FULLY_RESERVED`.
  - Automated management command `expire_stale_listings`: marks uncollected bookings past deadline as `EXPIRED`.
  - Write automated tests for successful handshake and cancellation inventory restoration.
- **Verification Gate:**
  - Run `python manage.py test apps.reservations` — 100% pass rate.
  - Full end-to-end simulated walk-through: Reserve $\to$ Reveal Code $\to$ Confirm Pickup $\to$ Inventory reflects final state.

---

### Phase 6: Reporting, Moderation & Food Safety Governance (`apps/moderation`)
- **Goal:** Enable users to report unsafe food or scams, and give admins one-click moderation tools.
- **Tasks:**
  - Create `ListingReport` model (reason, details, status).
  - Add "Report Listing" modal and endpoint accessible to authenticated users.
  - Add auto-quarantine logic: if a listing receives 2 reports, status changes to `SUSPENDED`.
  - Configure Django Admin queue for moderators with one-click actions: "Suspend Listing", "Dismiss Report", "Ban User".
  - Ensure prominent food safety disclaimers are present on all listing pages.
- **Verification Gate:**
  - Run moderation test suite. Report a test listing twice, verify it is immediately removed from the public feed.

---

### Phase 7: Community Impact Analytics & Statistics (`apps/impact`)
- **Goal:** Compute and showcase verifiable redistribution impact.
- **Tasks:**
  - Implement aggregation service:
    - Food Listed vs. Food Reserved vs. Food Confirmed Collected (kg/portions).
    - Total community financial savings (₦).
    - Meals provided equivalent.
  - Build public impact counter on homepage and detailed stats page.
  - Write tests verifying that uncollected or cancelled reservations are mathematically excluded from "Rescued Food".
- **Verification Gate:**
  - Run impact calculation tests. Confirm formulas strictly match PRD specifications.

---

### Phase 8: Hardening, End-to-End Testing & Deployment Readiness
- **Goal:** Prepare the application for production deployment.
- **Tasks:**
  - Create seed script (`populate_sample_data`) with realistic Ilorin test fixtures (Mandate farmers, Fate bakeries, Tanke students).
  - Run Django security check: `python manage.py check --deploy`.
  - Configure WhiteNoise for production static file serving.
  - Write production configuration templates (`gunicorn.service`, `nginx.conf`, `Dockerfile`).
  - Prepare developer documentation and deployment guide.
- **Verification Gate:**
  - Full regression test suite passes with zero failures.
  - Clean deployment check.

