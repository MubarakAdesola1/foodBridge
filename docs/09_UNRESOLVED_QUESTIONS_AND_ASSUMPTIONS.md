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

## 2. Resolved Stakeholder Decisions

The following product decisions were reviewed and approved by the project stakeholder:

### Decision 1: Reservation Hold Timeout Window
- **Approved Policy:** A reservation holds inventory for a maximum of **2 hours** or until the listing's `collection_end` deadline, **whichever is shorter**.
- If the recipient does not present the Verification Code to the donor and complete pickup within this window, the scheduled sweeper automatically transitions the reservation to `EXPIRED` and restores the items to the available inventory pool.

### Decision 2: Active Reservation Limits
- **Approved Policy:** Regular users (`RECIPIENT_BUYER`) are capped at a maximum of **3 active pending reservations** simultaneously to eliminate inventory hoarding.
- Verified non-profits (`CHARITY_NGO`) are granted a higher concurrency allowance (up to 10 active reservations) to facilitate bulk redistribution.

### Decision 3: Seed Ilorin Neighborhood Taxonomy
- **Approved List:**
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
  11. Irewolede
  12. Airport / Eyenkorin axis

### Decision 4: Packaging and Container Policy
- **Approved Policy:** The listing creation form includes a mandatory checkbox: `"Bring Your Own Bag/Container (BYOC)"`. Listings will explicitly indicate whether packaging is provided by the donor or required to be brought by the recipient.

### Decision 5: Pickup Inspection & Dispute Protocol
- **Approved Policy:** If a recipient arrives at pickup and finds the food unwholesome or contrary to description, they simply decline the handover and do **not** disclose the Verification Code. The recipient taps "Decline / Cancel Pickup" with reason "Food condition does not match description", triggering an audit log and incrementing the seller's dispute counter for moderator review.


