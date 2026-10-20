# FoodBridge Ilorin: Product Requirements Document (PRD)

**Document Version:** 1.0.0  
**Status:** Approved for Implementation Planning  
**Target Region:** Ilorin, Kwara State, Nigeria  
**Target Currency:** Nigerian Naira (NGN / ₦)  

---

## 1. Executive Summary & Vision

**FoodBridge Ilorin** is a hyper-local food redistribution platform engineered to bridge the gap between food abundance and food scarcity in Ilorin, Kwara State. In agricultural markets (e.g., Mandate, Ipata, Oja Oba), commercial bakeries, restaurants, grocery stores, and households, substantial quantities of wholesome, edible food are routinely lost or discarded due to short shelf lives, cosmetic imperfections, or daily overproduction. Concurrently, thousands of students (University of Ilorin, Kwara State Polytechnic, Al-Hikmah University), low-income households, and charitable organizations face food budget constraints.

FoodBridge Ilorin transforms this surplus into social and economic value by enabling food owners to either:
1. **Donate surplus food for free** to individuals and registered charities.
2. **Sell surplus food at a steep discount** to recoup production costs while providing affordable sustenance to the community.

The platform emphasizes **data integrity, transactional safety, server-side permission enforcement, and clear food-safety disclaimers**. The ultimate objective is a replicable, sustainable social enterprise model capable of expanding across Nigerian urban centers.

---

## 2. Problem Statement & Local Context

### 2.1 The Problem in Ilorin
- **Post-Harvest and Wholesale Loss:** Peri-urban farmers and market wholesalers in Kwara State frequently face gluts of perishable crops (tomatoes, peppers, tubers, fruits) during harvest cycles, resulting in severe spoilage due to storage and refrigeration deficits.
- **Retail and Commercial Waste:** Local bakeries and cooked-food eateries (bukas, fast food joints) prepare batches daily; unsold fresh items are often dumped at the end of business hours.
- **Economic Hardship:** High food inflation in Nigeria severely limits purchasing power for working families, small traders, and tertiary students across Ilorin.
- **Logistical Friction:** Charities, orphanages, and food pantries have no structured, reliable channel to identify nearby food surpluses before they spoil.

### 2.2 Why Existing Alternatives Fail
- **Social Media (WhatsApp/X/Instagram):** Posts lack real-time inventory tracking, resulting in multiple claimants for the same item, chaotic direct messages, no location verification, and no structured collection deadlines.
- **Traditional Waste Management:** Treats surplus edible food as refuse rather than a redistributable resource.

---

## 3. User Personas & Ecosystem Actors

| Persona | Role | Primary Motivations | Key Needs from FoodBridge |
| :--- | :--- | :--- | :--- |
| **Commercial Food Businesses** | Donors / Discount Sellers (Bakeries, Restaurants, Supermarkets) | Recover marginal cost on surplus; reduce waste disposal costs; corporate social responsibility (CSR). | Fast listing flow (under 2 minutes); explicit collection deadlines; clear reservation tracking; no over-promising inventory. |
| **Market Traders & Farmers** | Donors / Bulk Sellers (Mandate, Ipata, Oja Oba traders) | Offload perishable surplus before total spoilage occurs; connect with bulk buyers or NGOs. | Support for customary Nigerian food units (baskets, crates, tubers, paint buckets); clear pickup landmarks. |
| **Households & Individuals** | Donors / Recipients | Clear home pantry before travel; donate excess event/ceremony food; find affordable groceries. | Simple mobile interface; privacy protection; clear neighborhood zones (e.g., Tanke, Fate, GRA). |
| **Students & Low-Income Families** | Discount Buyers / Recipients | Stretch limited monthly food allowances; access clean, discounted cooked food and staples. | Low-bandwidth mobile web browsing; immediate reservation confirmation; pickup instructions and contact info. |
| **Charities & NGOs** | Bulk Community Recipients | Source consistent food supply for orphanages, rehabilitation centers, and community outreach. | Priority view for bulk donations; verifiable donor credentials; impact reporting data for their donors. |
| **Platform Administrators** | System Stewards & Moderators | Ensure platform safety, moderate prohibited listings, resolve flags, track community impact. | Server-rendered moderation queue; user ban/suspend capabilities; aggregate metrics. |

---

## 4. Key Performance Indicators (KPIs) & Impact Metrics

The success of FoodBridge Ilorin will be evaluated along four measurable dimensions:

1. **Volume of Food Rescued:** Total aggregated kilograms/portions listed, reserved, and verified as collected.
2. **Economic Value Redistributed:** Total financial savings realized by recipients (Original Market Value minus Discounted Price).
3. **Redistribution Velocity:** Average time elapsed between listing creation and successful reservation.
4. **Collection Completion Rate:** Percentage of confirmed reservations that culminate in verified physical pickup (Target: >85%).

> [!IMPORTANT]
> **Measurement Integrity Rule:** Impact metrics must mathematically distinguish between **Food Listed**, **Food Reserved**, and **Food Confirmed Collected**. Only food with confirmed physical collection may be reported as "Rescued / Saved".

---

## 5. End-to-End User Journeys

### Journey A: Commercial Bakery Offloading Surplus (Discounted Sale)
1. At 6:00 PM, a bakery manager in Fate, Ilorin, has 15 unsold loaves of sliced bread expiring in 48 hours.
2. The manager logs into FoodBridge, taps "Create Listing", uploads a photo, sets title "Fresh Sliced Bread (15 Loaves)", selects category "Bakery", sets quantity to 15 loaves.
3. Sets original price: ₦1,200 per loaf; sets discounted price: ₦500 per loaf (58% discount).
4. Specifies collection window: 6:30 PM – 9:00 PM today at Fate roundabout branch.
5. Submits listing. The listing immediately appears in the active feed.

### Journey B: University Student Reserving Food
1. A student in Tanke opens FoodBridge on their mobile browser, filters by "Bakery" and location "Fate".
2. Sees the bakery listing with 15 loaves available.
3. Selects quantity: 2 loaves.
4. Clicks "Reserve". The platform atomically checks available inventory and decrements the counter to 13.
5. The system issues a unique 6-character Collection Verification Code (e.g., `FB-7429`) and displays the bakery's exact pickup address and payment instructions (₦1,000 cash/transfer upon pickup).
6. The student visits the bakery at 7:30 PM, presents the verification code and pays the baker ₦1,000.
7. The bakery clicks "Confirm Collection" on their dashboard, entering/verifying the code. The transaction is marked Completed.

### Journey C: Market Farmer Donating Perishable Produce to an NGO
1. A farmer at Mandate Market has 4 crates of ripe tomatoes that must be utilized within 24 hours.
2. The farmer creates a listing marked as **"Free Donation"**, quantity: 4 crates, collection deadline: 2:00 PM tomorrow.
3. A local orphanage director receives notification / checks the platform, reserves all 4 crates for the orphanage kitchen.
4. The listing status immediately flips to "Fully Reserved".
5. The orphanage vehicle collects the crates from the Mandate stall, provides the verification PIN, and the farmer confirms collection.

---

## 6. Non-Functional Requirements (NFRs)

1. **Mobile-First & Low Bandwidth:** 
   - Over 85% of traffic in Nigeria is mobile. The web interface must be lightweight, load quickly on 3G connections, and avoid heavy JavaScript bundles.
   - User-uploaded images must be automatically resized and compressed on the server before storage.
2. **Data Consistency & Concurrency Protection:**
   - Under high demand (e.g., highly discounted cooked food), multiple users may attempt to reserve the final quantity simultaneously. The system must prevent over-allocation through atomic database transactions and row-level locking (`select_for_update`).
3. **Security & Privacy:**
   - Strict password hashing using industry-standard algorithms.
   - Contact numbers and precise pickup landmarks must only be disclosed to users with an active, confirmed reservation.
   - Protection against CSRF, SQL Injection, and Cross-Site Scripting (XSS).
4. **Food Safety & Disclaimer Transparency:**
   - The platform is an information and connection broker, not a certified food testing agency. Prominent disclaimers must state that food safety inspections remain the shared responsibility of donor and recipient. Every listing must record storage condition, food status, and allergen disclosures.

