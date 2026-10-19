# FoodBridge Ilorin: Unresolved Questions & Key Assumptions

**Document Version:** 1.0.0  
**Status:** Awaiting Stakeholder Clarification / Input  

---

## 1. Explicit Architectural & Operational Assumptions

During the architectural design of FoodBridge Ilorin, the following key assumptions were made to deliver a robust, secure, and lean MVP:

### Assumption 1: Financial Settlement on Collection
- **Assumption:** In the initial MVP version, for `DISCOUNTED_SALE` listings, payments are settled directly between buyer and seller at the time of physical handover (via cash or instant Nigerian mobile bank transfer / USSD).
- **Rationale:** Integrating an online payment gateway (e.g., Paystack or Flutterwave) in v1 introduces severe operational complexity: escrow licensing regulations, handling refund disputes for food rejected on pickup, gateway transaction fees, and payout reconciliation. Direct settlement allows immediate launch and zero fee deduction for local businesses.

### Assumption 2: Landmark & Neighborhood Selection over Google Maps API
- **Assumption:** Food discovery and location guidance will rely on curated Ilorin neighborhood dropdowns and explicit landmark descriptions, rather than an interactive Google Maps / Leaflet GPS interface.
- **Rationale:** In Ilorin, street addresses are frequently informal or poorly indexed on digital maps; residents navigate primarily by landmarks (e.g., "Opposite Tanke Junction Police Post", "Beside Mandate Market Gate 2"). Eliminating map API keys reduces third-party billing costs, prevents page load latency on mobile networks, and prevents API key exposure.

### Assumption 3: In-App Notifications with Direct Contact Links
- **Assumption:** MVP notifications will be rendered in-app via session alerts and user dashboards, accompanied by one-click "Call Donor" / "Message on WhatsApp" links (`tel:` and `https://wa.me/` URLs).
- **Rationale:** Integrating programmatic SMS (via Termii or Twilio) carries recurring per-SMS costs in Nigeria (₦4–₦6 per SMS) and potential DND (Do-Not-Disturb) delivery failures. WhatsApp click-to-chat links provide an instant, zero-cost communication channel already universally adopted across Kwara State.

### Assumption 4: Scheduled Management Command for Expiration
- **Assumption:** Automatic expiration of listings and uncollected reservations will be driven by a standard Django management command (`python manage.py expire_stale_listings`) executed via a local Linux `cron` schedule or periodic task.
- **Rationale:** Avoids the infrastructure overhead of managing Celery, Redis, and message broker daemons during local development and early deployment.

---

## 2. Key Unresolved Questions for Stakeholder Alignment

Before commencing Phase 0 implementation, the solo developer and project stakeholders should review and resolve the following product decisions:

### Question 1: Reservation Hold Timeout Window
- **Context:** If a listing has a collection window from 10:00 AM to 6:00 PM, and a user reserves food at 10:30 AM:
  - *Option A:* The reservation holds the inventory until the collection window closes at 6:00 PM.
  - *Option B (Recommended):* The reservation holds the inventory for a maximum of **2 hours** (or until collection window ends, whichever is shorter). If the recipient does not collect and confirm within 2 hours, the reservation automatically lapses and restocks the item so someone else can claim it.
- *Decision Needed:* Should we implement a fixed 2-hour reservation timeout or hold until the listing's final deadline?

### Question 2: Maximum Concurrent Active Reservations per User
- **Context:** To prevent bad actors or hoarders from locking down inventory across multiple bakeries or markets:
  - *Option A:* Limit regular users to a maximum of **2 or 3 active pending reservations** simultaneously.
  - *Option B:* Allow unlimited reservations.
- *Recommendation:* Enforce a cap of 3 active pending reservations for `RECIPIENT_BUYER` accounts, while granting higher limits to verified `CHARITY_NGO` accounts.

### Question 3: Predefined Ilorin Neighborhood Taxonomy
- **Context:** What initial list of neighborhoods and zones should be seeded into the system?
- *Proposed List:*
  1. Tanke (University of Ilorin axis / Tipper Garage)
  2. Fate / Basin
  3. GRA (Government Reserved Area)
  4. Taiwo / Taiwo Isale
  5. Mandate / Adewole
  6. Ipata / Gambari / Oja Oba
  7. Post Office / Challenge / Unity
  8. Kulende / Sango / Maraba
  9. Ganmo / Amoyo
  10. Oloje / Ogidi
- *Decision Needed:* Are there additional key areas or agricultural hubs in or around Ilorin that should be added to the seed taxonomy?

### Question 4: Packaging and Containers Policy
- **Context:** When picking up cooked food, bakery items, or bulk produce (e.g. tomatoes, grains):
  - Should listings include a boolean flag: `"Bring Your Own Container (BYOC)"`?
- *Recommendation:* Include a `"Container / Packaging Provided"` vs. `"Bring Your Own Bag/Bowl"` field on the listing creation form to prevent disputes at pickup.

### Question 5: Rejection / Dispute Protocol at Handshake
- **Context:** If a recipient arrives at the pickup point and finds the food is spoiled, bruised, or not as described:
  - *Protocol:* The recipient simply declines the item and does not disclose the Verification Code. The recipient taps "Decline / Cancel Pickup" and selects reason "Food condition does not match description".
  - If a listing receives a rejection of this nature, does it automatically trigger an administrative flag on the seller?
