# FoodBridge Ilorin: Security & Risk Assessment

**Document Version:** 1.0.0  
**Framework:** STRIDE Threat Modeling & Food Safety Governance  

---

## 1. STRIDE Threat Analysis & Mitigations

| Threat Category | Potential Vector in FoodBridge | Likelihood & Impact | Mitigation Strategy |
| :--- | :--- | :--- | :--- |
| **Spoofing (Identity)** | Malicious actors creating fake accounts posing as reputable bakeries, supermarkets, or registered NGOs. | Medium / High | - Distinct role-based onboarding.<br>- Verified badge (`is_verified`) only granted after admin document verification.<br>- Enforce unique email and Nigerian phone format validation. |
| **Tampering (Data)** | A user attempting to edit another user's food listing or alter reserved quantities in transit. | High / Critical | - Strict server-side permission checks in Django views and services (`if listing.owner != request.user: raise PermissionDenied`).<br>- Form validation of all inputs on server.<br>- CSRF token enforcement on all POST/PUT/DELETE requests. |
| **Repudiation** | A recipient claiming they never collected food, or a donor claiming the recipient never showed up. | Medium / Medium | - Dual-key verification handshake: Recipient holds secret 6-character Verification Code (`FB-XXXX`); Donor must enter it to close transaction.<br>- Audit timestamps recorded for `reserved_at`, `collected_at`, and `cancelled_at`. |
| **Information Disclosure** | Scraping of donor phone numbers and private addresses by web crawlers or malicious actors. | High / High | - **Privacy Firewall:** Full street address and donor phone numbers are **hidden from public view**.<br>- Only neighborhood landmark (e.g., "Near Tanke Junction") is public.<br>- Full address and contact number are unlocked **only** after a user places a valid, confirmed reservation. |
| **Denial of Service (DoS)** | "Inventory Hoarding": Malicious users reserving all available inventory across multiple listings without intending to pick up, starving legitimate users. | High / High | - Rate limiting: Maximum of 3 active `PENDING` reservations per user at any one time.<br>- Reservation hold window: Unclaimed items automatically expire at deadline.<br>- Accounts with repeated no-shows flagged for administrative review/suspension.<br>- Image upload limits: Max 5MB per image, capped at 3 images per listing. |
| **Elevation of Privilege** | Normal user accessing `/admin/` portal or executing moderator actions (suspending listings). | Low / Critical | - Django built-in permission model enforcing `is_staff` and `is_superuser`.<br>- Custom middleware and mixins ensuring regular users cannot access administrative views. |

---

## 2. Food Safety & Public Health Risk Governance

The greatest non-technical risk to FoodBridge Ilorin is the distribution of spoiled, adulterated, or improperly stored food resulting in foodborne illness.

### 2.1 Legal & Operational Safeguards
1. **Explicit Role as a Communications Intermediary:**
   - Under Nigerian consumer protection and contract principles, terms of service must explicitly state that FoodBridge is an information platform and marketplace facilitator, not the producer, handler, or certifier of food.
2. **Clear Condition Categories:**
   - Listings must classify food under strict ratings (`FRESH_SURPLUS`, `NEAR_BEST_BEFORE`, `COSMETIC_IMPERFECTION`, `DAY_END_SURPLUS`).
3. **Mandatory Storage & Reheating Instructions:**
   - Sellers must specify whether food requires immediate consumption, chilling, or boiling/reheating.
4. **Prohibited High-Risk Items:**
   - Ban unsealed prepared seafood, previously served buffet leftovers, and unpasteurized milk.
5. **Rapid Moderation & Takedown:**
   - Prominent "Report Listing" button on every food page.
   - If a listing receives 2 reports, it is automatically hidden pending human moderator review.

---

## 3. Physical Safety & In-Person Meetup Safeguards

Because FoodBridge operates via self-collection in Ilorin, in-person pickups carry personal safety risks (e.g., theft, harassment, or unsafe locations).

### 3.1 Platform Design Rules
- **Public Landmark Preference:** Listing forms guide donors to select well-known, public, well-lit meetup locations (e.g., commercial storefronts, market stalls, major road junctions in Tanke, Fate, Post Office, GRA, Mandate Market).
- **Daylight Hours Recommended:** Default collection windows encourage daytime or early evening pickups.
- **Direct Communication:** Once a reservation is confirmed, both parties can communicate via verified phone numbers to coordinate exact handover.

---

## 4. Technical Application Security Controls

### 4.1 Injection & Database Security
- **No Raw SQL:** All database interactions will use the Django ORM, which parameterizes all SQL queries automatically, preventing SQL injection vulnerabilities.
- **Cross-Site Scripting (XSS):** Django templates automatically HTML-escape all variables by default. User-generated text in descriptions will never be rendered with `|safe` unless sanitized via a whitelist HTML sanitizer (Bleach).

### 4.2 File Upload & Media Security
- **Extension & Magic Byte Verification:** Reject files that masquerade as images (e.g., `.php` or `.sh` files renamed to `.png`). Use Python `Pillow` to verify that the uploaded payload is a genuine, decodable image.
- **EXIF Stripping:** Smartphone photos contain EXIF metadata including GPS latitude/longitude of the donor's home. Pillow will re-encode the image, stripping all EXIF metadata before saving to storage.
- **Static Storage Separation:** Uploaded media files are stored separately from application source code and served with `Content-Disposition` or non-executable MIME headers.

### 4.3 Concurrency & Race Condition Defense
- **The Double-Booking Exploit:** If Listing A has 1 portion remaining, two buyers clicking "Reserve" at the exact same millisecond must not both receive reservations.
- **Defense Mechanism:** Django `transaction.atomic()` combined with `select_for_update()`. The first transaction acquires an exclusive row-level lock in PostgreSQL; the second transaction waits, re-reads the updated `available_quantity` (which is now 0), and receives a clean validation rejection rather than corrupting the database.

