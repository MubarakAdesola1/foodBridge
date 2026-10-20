# FoodBridge Ilorin: Core Business Rules & State Transition Logic

**Document Version:** 1.0.0  
**Authority:** Technical Specification & Business Logic Standard  

---

## 1. Listing Classification & Pricing Rules

### Rule 1.1: Listing Modes (Donation vs. Discounted Sale)
- Every food listing must be explicitly categorized as either:
  1. `DONATION`: Free food. The system strictly enforces `original_price = 0.00` and `discounted_price = 0.00`.
  2. `DISCOUNTED_SALE`: Surplus food sold at a discount.
- For `DISCOUNTED_SALE`, the following mathematical conditions must be met:
  $$\text{discounted\_price} > 0.00$$
  $$\text{discounted\_price} \le \text{original\_price}$$
- Listings with negative prices or non-zero donation prices will be rejected at the server form validation level.

### Rule 1.2: Measurement Units & Granularity
- Quantities must not be ambiguous (e.g., "some bread" or "a few items" is prohibited).
- The unit of measurement must be chosen from the approved system enumeration:
  - Metric: `Kilograms (Kg)`, `Grams (g)`
  - Catering/Cooked: `Portions / Plates`, `Packs`
  - Bakery: `Loaves`, `Pieces`
  - Agricultural/Market: `Crates`, `Baskets`, `Paint Buckets`, `Tubers`
- The `total_quantity` must be greater than zero.

---

## 2. Listing Lifecycle & State Machine

```mermaid
stateDiagram-v2
    [*] --> DRAFT : Creator initializes post
    DRAFT --> ACTIVE : Creator publishes listing
    ACTIVE --> FULLY_RESERVED : available_quantity becomes 0
    FULLY_RESERVED --> ACTIVE : A reservation is cancelled
    ACTIVE --> WITHDRAWN : Owner removes listing
    FULLY_RESERVED --> WITHDRAWN : Owner cancels all remaining pickups
    ACTIVE --> EXPIRED : collection_end_time passed
    FULLY_RESERVED --> EXPIRED : collection_end_time passed
    ACTIVE --> COMPLETED : All reservations collected
    FULLY_RESERVED --> COMPLETED : All reservations collected
    ACTIVE --> SUSPENDED : Admin moderates due to flag
    FULLY_RESERVED --> SUSPENDED : Admin moderates due to flag
```

### Rule 2.1: Listing States
1. `DRAFT`: Incomplete listing; visible only to the creator; not discoverable.
2. `ACTIVE`: Live on the feed; `available_quantity > 0`; accepts reservations.
3. `FULLY_RESERVED`: `available_quantity == 0`, but not all items have been collected yet. Disallowed from accepting new reservations.
4. `COMPLETED`: All units have been verified as collected by recipients.
5. `EXPIRED`: The `collection_end_time` has elapsed. Disallowed from accepting new reservations.
6. `WITHDRAWN`: Voluntarily cancelled by the listing owner. Any pending reservations are cancelled, and reservees are notified.
7. `SUSPENDED`: Temporarily or permanently hidden by platform administrators following a moderation review.

---

## 3. Reservation & Quantity Management Rules

### Rule 3.1: Strict Inventory Ceiling (No Over-Reservation)
- A user can never reserve more quantity than `listing.available_quantity`.
- The system must prevent over-reservation under high concurrent traffic using PostgreSQL row-level locks:
  ```python
  # Core transactional rule executed in reservations/services.py
  with transaction.atomic():
      listing = FoodListing.objects.select_for_update().get(id=listing_id)
      
      if listing.status != ListingStatus.ACTIVE:
          raise ListingNotActiveError("This listing is no longer accepting reservations.")
      
      if listing.collection_end <= timezone.now():
          raise ListingExpiredError("The collection deadline for this listing has passed.")
          
      if requested_quantity > listing.available_quantity:
          raise InsufficientQuantityError(f"Only {listing.available_quantity} {listing.unit} remaining.")
      
      # Atomic decrement
      listing.available_quantity -= requested_quantity
      if listing.available_quantity == 0:
          listing.status = ListingStatus.FULLY_RESERVED
      listing.save()
  ```

### Rule 3.2: Self-Reservation Prohibition
- A listing owner cannot reserve their own food items. The server checks `listing.owner != request.user` before initiating a reservation.

### Rule 3.3: Verification Code Generation
- Each reservation must receive an unambiguous, human-readable 6-character alphanumeric verification code prefixed by `FB-`:
  - Character set: `[2, 3, 4, 5, 6, 7, 8, 9, A, B, C, D, E, F, G, H, J, K, M, N, P, Q, R, S, T, U, V, W, X, Y, Z]`
  - Ambiguous characters excluded: `0` (Zero), `O` (letter O), `1` (One), `I` (letter I), `L` (letter L).
  - Example: `FB-9K2M`, `FB-4H7T`.

---

## 4. Reservation Lifecycle & Cancellation Rules

```mermaid
stateDiagram-v2
    [*] --> PENDING : User creates reservation
    PENDING --> COMPLETED : Donor validates Verification Code
    PENDING --> CANCELLED_BY_RECIPIENT : Recipient cancels before collection window
    PENDING --> CANCELLED_BY_DONOR : Donor cancels (e.g., unexpected spoilage)
    PENDING --> EXPIRED : Collection window ends without pickup
```

### Rule 4.1: Reservation Cancellation & Automatic Inventory Restoration
- When a reservation in `PENDING` status is cancelled (by either recipient or donor):
  1. The reservation status changes to `CANCELLED_BY_RECIPIENT` or `CANCELLED_BY_DONOR`.
  2. The reserved quantity is atomically added back to `listing.available_quantity`.
  3. If the listing was in `FULLY_RESERVED` status and the collection deadline has not passed, the listing status reverts to `ACTIVE`.
  4. The cancellation event, user ID, timestamp, and optional reason are recorded in the audit log.

### Rule 4.2: Expiration of Unclaimed Reservations
- If a reservation remains in `PENDING` status after `listing.collection_end_time`:
  - The scheduled expiration task marks the reservation as `EXPIRED`.
  - Unclaimed inventory is **not** restored to an expired listing (since the food is no longer suitable for redistribution).
  - Unclaimed reservations do not count toward verified impact metrics.

---

## 5. Collection Verification Handshake Rules

### Rule 5.1: Physical Verification Prerequisite
- A reservation cannot be marked `COMPLETED` without the donor confirming the recipient's secret `verification_code`.
- The recipient reveals the code only upon physically meeting the donor and inspecting the food.
- Submitting the correct code immediately transitions the reservation to `COMPLETED` and records `collected_at = NOW()`.
- Once marked `COMPLETED`, a transaction is permanent and cannot be cancelled or refunded through the automated engine.

---

## 6. Food Safety & Legal Disclaimer Rules

### Rule 6.1: Non-Warranty Disclaimer
- **Mandatory platform disclaimer:** *"FoodBridge Ilorin facilitates the connection between donors/sellers and recipients. FoodBridge does not cook, inspect, handle, pack, or certify food safety. All recipients must exercise caution, inspect food prior to consumption, and adhere to stated storage and reheating guidelines."*
- This disclaimer must be agreed to upon user registration and displayed prominently on every listing details page and reservation confirmation view.

### Rule 6.2: Mandatory Condition Rating
- Donors/sellers must categorize items under one of four unambiguous condition ratings:
  1. `FRESH_SURPLUS`: Prepared or harvested today; prime condition.
  2. `NEAR_BEST_BEFORE`: Packaged dry or canned goods approaching manufacturer date.
  3. `COSMETIC_IMPERFECTION`: Edible farm produce with superficial marks.
  4. `DAY_END_SURPLUS`: Cooked foods requiring consumption within a strictly defined window.

### Rule 6.3: Prohibited Food Items
- The platform strictly prohibits:
  - Food past its official expiration / "Use By" date (distinguished from "Best Before" on dry goods).
  - Opened or half-eaten consumer leftovers.
  - Meat or seafood that has broken cold chain storage.
  - Homemade canned or fermented goods with risk of botulism.

---

## 7. Impact Statistics Computation Rules

### Rule 7.1: Strict Entity Separation
To avoid misleading metrics, calculations must follow this taxonomy:
1. **Food Listed:** Sum of `total_quantity` across all listings created (excluding drafts and deleted items). Represents gross surplus surfaced.
2. **Food Reserved:** Sum of `quantity_reserved` across all `PENDING` and `COMPLETED` reservations. Represents community demand.
3. **Food Confirmed Rescued:** Sum of `quantity_reserved` across only `COMPLETED` reservations. **Only this metric may be publicized as "Food Saved"**.
4. **Estimated Financial Savings:**
   $$\sum (\text{original\_price} - \text{discounted\_price}) \times \text{quantity\_reserved}$$
   for all `COMPLETED` reservations.

---

## 8. Self-Collection Logistics Rules

### Rule 8.1: No Direct Delivery in MVP
- FoodBridge operates exclusively on a self-collection (pickup) model in Phase 1.
- Donors and recipients are solely responsible for traveling to the pickup point.
- Donors are strongly advised to select safe, well-lit, public landmarks in Ilorin (e.g., recognizable street junctions, market stalls, business storefronts) rather than secluded private residences.

