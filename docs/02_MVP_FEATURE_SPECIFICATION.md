# FoodBridge Ilorin: MVP Feature Specification

**Document Version:** 1.0.0  
**Scope Classification:** Minimal Viable Product (Phase 1) vs. Future Roadmap  

---

## 1. Scope Prioritization Matrix (MoSCoW Method)

To ensure high code quality, security, and reliability without getting bogged down in unnecessary complexity, the initial delivery is strictly scoped:

| Priority | Feature Domain | Key Deliverables |
| :--- | :--- | :--- |
| **MUST HAVE (MVP)** | Identity & Roles | Secure registration, session authentication, role differentiation (Donor/Seller, Recipient/Buyer, Charity/NGO). |
| **MUST HAVE (MVP)** | Listing Management | Create, edit, withdraw, and view food listings; image upload with compression; dual mode (Free Donation vs. Discounted Sale); custom Nigerian measurement units; collection time window. |
| **MUST HAVE (MVP)** | Discovery & Search | Feed with keyword search, category filters, neighborhood filters (Ilorin areas), donation vs. sale toggle, expiration countdown. |
| **MUST HAVE (MVP)** | Atomic Reservations | Concurrency-safe reservation engine with row-level locking; automatic inventory decrement; unique 6-character Collection Verification Code. |
| **MUST HAVE (MVP)** | Collection & Handshake | Donor dashboard verification tool; cancellation workflow with automatic inventory restoration; state transition logging. |
| **MUST HAVE (MVP)** | User Dashboards | Donor view (active listings, incoming reservations, completed transactions); Recipient view (active reservations, pickup instructions, collection history). |
| **MUST HAVE (MVP)** | Safety & Moderation | Flag/Report listing mechanism; admin moderation queue (approve/dismiss flags, suspend abusive listings/users); non-warranty food safety disclaimers. |
| **MUST HAVE (MVP)** | Impact Statistics | Real-time aggregate counters for: Total kg/portions listed, reserved, and collected; estimated ₦ saved. |
| **SHOULD HAVE (Post-MVP)** | Direct In-App Payments | Integration with Paystack or Flutterwave for cashless online escrow prior to collection. *(Excluded from MVP to avoid escrow licensing and chargeback liabilities).* |
| **SHOULD HAVE (Post-MVP)** | Automated SMS/WhatsApp Alerts | Direct messaging via Twilio or Termii to send instant reservation notifications when offline. |
| **COULD HAVE (v2.0)** | Third-Party Courier Integration | Delivery integration with local motorcycle (okada) dispatch couriers in Ilorin. |
| **WON'T HAVE (v1.0)** | Native iOS/Android Apps | The platform will operate exclusively as a responsive, mobile-first web application. |

---

## 2. Detailed MVP Feature Specifications

### 2.1 User Registration, Authentication & Profiles
- **Authentication Mechanism:** Standard Django session-based authentication with secure cookie flags (`HttpOnly`, `SameSite=Lax`, `Secure` in production).
- **Registration Fields:**
  - Full Name / Business Name (Required)
  - Email Address (Required, unique, used for login)
  - Phone Number (Required, formatted for Nigerian telecommunications: `080...`, `090...`, `+234...`)
  - Role:
    - `DONOR_SELLER`: Farmers, bakeries, restaurants, supermarkets, households.
    - `RECIPIENT_BUYER`: General public, students, budget shoppers.
    - `CHARITY_NGO`: Registered charities, orphanages, faith-based feeding programs (subject to admin verification flag).
  - Primary Neighborhood / Zone: Selection from predefined Ilorin neighborhoods (e.g., Tanke, Fate, GRA, Taiwo, Mandate, Ipata, Post Office, Ganmo, Kulende, Sango, Challenge, Adewole).
- **Authorization Enforcement:** Server-side decorators and mixins (`LoginRequiredMixin`, custom permission checks) preventing horizontal and vertical privilege escalation.

### 2.2 Food Listing Engine
- **Listing Data Schema:**
  - **Title:** e.g., "5 Crates of Ripe Beef Tomatoes" (Max 120 chars).
  - **Category:** Dropdown (Cooked Meals, Bakery & Pastries, Fruits & Vegetables, Grains & Tubers, Packaged/Canned Groceries, Dairy & Poultry, Other).
  - **Listing Type:**
    - `DONATION` (Price automatically fixed to ₦0.00).
    - `DISCOUNTED_SALE` (Requires original market price and discounted price).
  - **Pricing Rules:**
    - `discounted_price` must be strictly less than `original_price`.
    - `discounted_price` cannot be negative.
  - **Quantity & Units:**
    - `total_quantity`: Positive integer or decimal.
    - `available_quantity`: Derived/managed counter (must be $\ge 0$ and $\le total\_quantity$).
    - `unit`: Choice of standard metrics: `Kg`, `Grams`, `Portions/Plates`, `Loaves`, `Crates`, `Baskets`, `Tubers`, `Packs/Pieces`, `Paint Buckets`.
  - **Condition Rating:** Mandatory classification:
    - `FRESH_SURPLUS`: Prepared or harvested today; high fresh quality.
    - `NEAR_BEST_BEFORE`: Packaged food approaching manufacturer date within 1–7 days.
    - `COSMETIC_IMPERFECTION`: Edible produce with surface blemishes, odd shapes, or handling marks.
    - `DAY_END_SURPLUS`: End-of-day restaurant meals or bakery batches requiring immediate consumption.
  - **Safety & Storage Instructions:** Text area detailing storage requirement (e.g., "Keep refrigerated", "Reheat thoroughly before consumption", "Consume within 6 hours").
  - **Allergen Warnings:** Checkbox choices: Contains Nuts, Contains Dairy, Contains Gluten, Contains Seafood, None Known.
  - **Collection Window:**
    - `collection_start_time`: Datetime when pickup begins.
    - `collection_end_time`: Datetime when pickup closes (must be in the future and strictly after start time).
  - **Location & Landmark:**
    - Specific pickup address / stall number (only revealed in full after reservation).
    - Public landmark / Neighborhood (publicly visible on feed).
  - **Food Photograph:** Primary photo upload; server resizes to max $1200\times1200\text{px}$ and compresses JPEG to maintain web performance.

### 2.3 Search, Filtering & Food Discovery
- **Public Feed:** Displays only listings where `status = ACTIVE`, `available_quantity > 0`, and `collection_end_time > NOW()`.
- **Filtering Options:**
  - By Category (multi-select or dropdown).
  - By Type: "All", "Free Donations Only", "Discounted Sales Only".
  - By Neighborhood / Zone (Ilorin location filter).
  - By Urgency: Sort by "Ending Soonest", "Recently Listed", "Price: Low to High".
- **Search Query:** Search indexing across `title`, `description`, `neighborhood`, and `category`.

### 2.4 Concurrency-Safe Reservation Engine
- **Quantity Selection:** Users specify desired quantity between $1$ and `available_quantity`.
- **Atomic Deduction:**
  - Implemented inside `django.db.transaction.atomic()` with `select_for_update()` on the target `FoodListing` record.
  - If `available_quantity < requested_quantity`, transaction aborts with a descriptive validation error ("Sorry, only X items remain available").
  - If deduction brings `available_quantity == 0`, listing status automatically transitions from `ACTIVE` to `FULLY_RESERVED`.
- **Collection Verification Code:**
  - Upon successful reservation, system generates a cryptographically random, unambiguous 6-character alphanumeric code (e.g., `FB-9K2M`, avoiding confusing characters like `0/O` and `1/I`).
  - Stored in the `Reservation` record.
  - Rendered on the recipient's dashboard and reservation confirmation page.

### 2.5 Collection Verification & Handshake Workflow
- **Collection Handshake:**
  - Recipient arrives at collection venue during the stated collection window.
  - Recipient presents their Collection Verification Code to the donor/seller.
  - If discounted sale, recipient pays donor directly (cash or bank transfer).
  - Donor accesses their "Pending Collections" tab, enters the code (or clicks "Confirm" matching the recipient's name and code), and verifies the transaction.
  - System marks reservation status as `COMPLETED` and records `collected_at = NOW()`.
- **Cancellation & Restocking:**
  - **Recipient Cancellation:** Recipient can cancel prior to collection window end with an optional reason.
  - **Donor Cancellation:** Donor can cancel if an emergency arises or items spoiled unexpectedly.
  - **Automatic Restocking:** Any cancellation executes an atomic database operation returning the reserved quantity back to `available_quantity` and reverting the listing status to `ACTIVE` if it was `FULLY_RESERVED`.
- **Expiration Management:**
  - Scheduled management task checks for expired listings and uncollected reservations past `collection_end_time`.
  - Unclaimed reservations past deadline transition to `EXPIRED` without counting towards collected impact stats.

### 2.6 User Dashboards
- **Donor / Seller Dashboard:**
  - Metrics: Active listings count, Pending pickups count, Total food distributed.
  - Active Listings table: Title, quantity remaining, time left, quick action to "Withdraw" or "Edit".
  - Incoming Reservations table: Recipient name, quantity, total price, verification code input field, "Mark Collected" button, "Cancel Reservation" button.
- **Recipient Dashboard:**
  - Active Reservations tab: Item photo, title, donor business name, pickup landmark, full address, collection window countdown, Collection Verification Code, payment amount due, "Cancel Reservation" button.
  - Collection History tab: Past completed and cancelled pickups with timestamps.

### 2.7 Administrative Moderation & Safety Reporting
- **Report Listing Function:** Any authenticated user can click "Report Listing" on any food card.
  - Reasons: Spoiled/Unsafe food, Incorrect price/Scam, Offensive content, Inaccessible location, False availability.
  - Submitting a report creates a `ListingReport` record and notifies administrators.
- **Admin Review Queue (Django Admin):**
  - Moderation view of all pending reports.
  - One-click actions: "Suspend Listing" (instantly removes from feed and notifies pending reservees), "Dismiss Report", "Suspend User Account".

### 2.8 Impact Statistics Engine
- **Public Impact Banner:** Displayed on homepage and platform metrics page:
  - Total Food Rescued (kg / portions).
  - Estimated Community Financial Savings (₦).
  - Meals Provided Equivalent ($\text{kg} \times 2.5$ or standard nutritional portion factor).
- **Strict Distinction:**
  - $\text{Listed Quantity} \ge \text{Reserved Quantity} \ge \text{Verified Collected Quantity}$.
  - Only `status = COMPLETED` reservations count towards Verified Rescued Food.

