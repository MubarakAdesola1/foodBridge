# FoodBridge Ilorin: Database Design & Entity-Relationship Specifications

**Document Version:** 1.0.0  
**Database Target:** PostgreSQL 16 (Compatible with SQLite for Local Dev)  

---

## 1. Entity-Relationship Diagram (ERD)

```mermaid
erDiagram
    CUSTOM_USER ||--o{ FOOD_LISTING : "creates/owns"
    CUSTOM_USER ||--o{ RESERVATION : "places"
    CUSTOM_USER ||--o{ LISTING_REPORT : "files"
    CUSTOM_USER ||--o| USER_PROFILE : "has"
    FOOD_CATEGORY ||--o{ FOOD_LISTING : "categorizes"
    FOOD_LISTING ||--o{ LISTING_IMAGE : "contains"
    FOOD_LISTING ||--o{ RESERVATION : "receives"
    FOOD_LISTING ||--o{ LISTING_REPORT : "subject_of"

    CUSTOM_USER {
        bigint id PK
        string email UK "Login identifier"
        string phone "Nigerian format"
        string role "DONOR_SELLER, RECIPIENT_BUYER, CHARITY_NGO, ADMIN"
        string primary_neighborhood "Ilorin area"
        boolean is_verified
        boolean is_staff
        boolean is_active
        datetime date_joined
    }

    USER_PROFILE {
        bigint id PK
        bigint user_id FK, UK
        string organization_name
        string business_type "Supermarket, Bakery, Farm, NGO, Household"
        text address_landmark
        string preferred_contact "Phone, WhatsApp, Email"
        text bio
    }

    FOOD_CATEGORY {
        int id PK
        string name UK
        string slug UK
        string icon_name
        text description
        boolean is_active
    }

    FOOD_LISTING {
        bigint id PK
        bigint owner_id FK
        int category_id FK
        string title
        text description
        string listing_type "DONATION, DISCOUNTED_SALE"
        decimal original_price "NGN"
        decimal discounted_price "NGN"
        decimal total_quantity
        decimal available_quantity
        string unit "Kg, Portions, Loaves, Crates, etc."
        string condition_rating "FRESH_SURPLUS, NEAR_BEST_BEFORE, etc."
        text storage_instructions
        string allergens
        boolean bring_your_own_container "BYOC packaging policy"
        text collection_address "Full pickup location"
        string neighborhood "Ilorin zone"
        datetime collection_start
        datetime collection_end
        string status "ACTIVE, FULLY_RESERVED, COMPLETED, EXPIRED, WITHDRAWN, SUSPENDED"
        datetime created_at
        datetime updated_at
    }

    LISTING_IMAGE {
        bigint id PK
        bigint listing_id FK
        string image "Path / S3 Key"
        boolean is_primary
        datetime created_at
    }

    RESERVATION {
        bigint id PK
        bigint listing_id FK
        bigint recipient_id FK
        decimal quantity_reserved
        decimal total_price "NGN"
        string status "PENDING, COMPLETED, CANCELLED_BY_RECIPIENT, CANCELLED_BY_DONOR, EXPIRED"
        string verification_code UK "6-char alphanumeric PIN"
        datetime reserved_at
        datetime collected_at
        datetime cancelled_at
        text cancellation_reason
    }

    LISTING_REPORT {
        bigint id PK
        bigint listing_id FK
        bigint reported_by_id FK
        string reason "SPOILED, PRICING_SCAM, INAPPROPRIATE, MISREPRESENTATION"
        text details
        string status "PENDING, RESOLVED_REMOVED, DISMISSED"
        text admin_notes
        datetime created_at
        datetime resolved_at
    }

    IMPACT_METRIC_SNAPSHOT {
        bigint id PK
        date snapshot_date UK
        decimal total_kg_listed
        decimal total_kg_reserved
        decimal total_kg_collected
        decimal total_naira_saved
        int total_completed_transactions
    }
```

---

## 2. Table Specifications & Data Dictionaries

### 2.1 Table: `accounts_customuser`
Extends Django's `AbstractUser`, substituting username for a unique email login.

| Column | Type | Nullable | Constraints & Description |
| :--- | :--- | :--- | :--- |
| `id` | BigAutoField | No | Primary Key |
| `email` | EmailField (255) | No | Unique, indexed. Primary login identifier. |
| `first_name` | CharField (150) | No | Contact first name |
| `last_name` | CharField (150) | No | Contact last name |
| `phone` | CharField (20) | No | Nigerian format (`+234...` or `080...`) |
| `role` | CharField (20) | No | Choices: `DONOR_SELLER`, `RECIPIENT_BUYER`, `CHARITY_NGO`, `ADMIN`. Default: `RECIPIENT_BUYER` |
| `primary_neighborhood`| CharField (50) | No | Predefined choices (Tanke, Fate, GRA, Taiwo, Mandate, Ipata, etc.) |
| `is_verified` | BooleanField | No | Default `False`. True for validated businesses and accredited NGOs. |
| `is_active` | BooleanField | No | Standard Django account status flag. |
| `is_staff` | BooleanField | No | Admin portal access. |
| `date_joined` | DateTimeField | No | Account creation timestamp. |

### 2.2 Table: `accounts_userprofile`
Auxiliary business details.

| Column | Type | Nullable | Description |
| :--- | :--- | :--- | :--- |
| `id` | BigAutoField | No | Primary Key |
| `user_id` | OneToOneField | No | Foreign Key to `CustomUser` (CASCADE) |
| `organization_name`| CharField (200)| Yes | e.g. "Heritage Bakery", "Hope Orphanage" |
| `business_type` | CharField (50) | Yes | Bakery, Restaurant, Farm, Supermarket, NGO |
| `address_landmark` | TextField | Yes | Public guidance (e.g., "Opposite Tanke Junction Police Post") |
| `preferred_contact`| CharField (20) | No | `WHATSAPP`, `PHONE_CALL`, `EMAIL`. Default: `PHONE_CALL` |
| `bio` | TextField | Yes | Short background description |

### 2.3 Table: `listings_foodcategory`
Lookup table for cataloging food items.

| Column | Type | Nullable | Description |
| :--- | :--- | :--- | :--- |
| `id` | AutoField | No | Primary Key |
| `name` | CharField (100) | No | Unique (e.g., "Bakery & Pastries", "Cooked Meals") |
| `slug` | SlugField (100) | No | Unique URL-friendly slug |
| `icon_name` | CharField (50) | Yes | CSS/Heroicon identifier |
| `description` | TextField | Yes | Category description |
| `is_active` | BooleanField | No | Default `True` |

### 2.4 Table: `listings_foodlisting`
Core entity for food listings.

| Column | Type | Nullable | Constraints & Description |
| :--- | :--- | :--- | :--- |
| `id` | BigAutoField | No | Primary Key |
| `owner_id` | ForeignKey | No | References `CustomUser` (CASCADE or PROTECT) |
| `category_id` | ForeignKey | No | References `FoodCategory` (PROTECT) |
| `title` | CharField (150) | No | Title of surplus post |
| `description` | TextField | No | Detailed description |
| `listing_type` | CharField (20) | No | `DONATION` or `DISCOUNTED_SALE` |
| `original_price` | DecimalField(10,2)| No | Default `0.00`. In Nigerian Naira (₦). |
| `discounted_price`| DecimalField(10,2)| No | Default `0.00`. ₦0.00 if `DONATION`. |
| `total_quantity` | DecimalField(8,2) | No | Total quantity offered (e.g., 20.00) |
| `available_quantity`| DecimalField(8,2)| No | Remaining available quantity ($\ge 0$) |
| `unit` | CharField (30) | No | `KG`, `PORTIONS`, `LOAVES`, `CRATES`, `BASKETS`, `TUBERS`, `PIECES` |
| `condition_rating` | CharField (30) | No | `FRESH_SURPLUS`, `NEAR_BEST_BEFORE`, `COSMETIC_IMPERFECTION`, `DAY_END_SURPLUS` |
| `storage_instructions`| TextField | Yes | "Keep chilled", "Reheat before consumption" |
| `allergens` | CharField (255) | Yes | Comma-separated allergen warnings |
| `bring_your_own_container`| BooleanField | No | Default `False`. True if recipient must bring containers. |
| `collection_address`| TextField | No | Full private pickup address |
| `neighborhood` | CharField (50) | No | Public zone (Tanke, Fate, Mandate, etc.) |
| `collection_start` | DateTimeField | No | Pickup start window |
| `collection_end` | DateTimeField | No | Pickup end window (expiry) |
| `status` | CharField (20) | No | `DRAFT`, `ACTIVE`, `FULLY_RESERVED`, `COMPLETED`, `EXPIRED`, `WITHDRAWN`, `SUSPENDED` |
| `created_at` | DateTimeField | No | `auto_now_add=True` |
| `updated_at` | DateTimeField | No | `auto_now=True` |

### 2.5 Table: `listings_listingimage`
User-uploaded photographs of food listings.

| Column | Type | Nullable | Description |
| :--- | :--- | :--- | :--- |
| `id` | BigAutoField | No | Primary Key |
| `listing_id` | ForeignKey | No | References `FoodListing` (CASCADE) |
| `image` | ImageField | No | Storage path / S3 key |
| `is_primary` | BooleanField | No | Default `False` (first uploaded is True) |
| `created_at` | DateTimeField | No | `auto_now_add=True` |

### 2.6 Table: `reservations_reservation`
Captures booking transactions and inventory claims.

| Column | Type | Nullable | Constraints & Description |
| :--- | :--- | :--- | :--- |
| `id` | BigAutoField | No | Primary Key |
| `listing_id` | ForeignKey | No | References `FoodListing` (PROTECT) |
| `recipient_id` | ForeignKey | No | References `CustomUser` (PROTECT) |
| `quantity_reserved`| DecimalField(8,2)| No | Quantity reserved by this recipient ($>0$) |
| `total_price` | DecimalField(10,2)| No | Calculated: `quantity_reserved * listing.discounted_price` |
| `status` | CharField (30) | No | `PENDING`, `COMPLETED`, `CANCELLED_BY_RECIPIENT`, `CANCELLED_BY_DONOR`, `EXPIRED` |
| `verification_code`| CharField (8) | No | Unique 6-char alphanumeric PIN (e.g., `FB-7M9K`) |
| `reserved_at` | DateTimeField | No | Timestamp reservation was placed |
| `collected_at` | DateTimeField | Yes | Timestamp of verified collection handshake |
| `cancelled_at` | DateTimeField | Yes | Timestamp of cancellation (if cancelled) |
| `cancellation_reason`| TextField | Yes | Optional explanation for cancellation |

### 2.7 Table: `moderation_listingreport`
Flagging mechanism for community safety.

| Column | Type | Nullable | Description |
| :--- | :--- | :--- | :--- |
| `id` | BigAutoField | No | Primary Key |
| `listing_id` | ForeignKey | No | References `FoodListing` (CASCADE) |
| `reported_by_id` | ForeignKey | No | References `CustomUser` (CASCADE) |
| `reason` | CharField (30) | No | `SPOILED_FOOD`, `PRICING_SCAM`, `INACCESSIBLE_LOCATION`, `MISREPRESENTATION`, `OTHER` |
| `details` | TextField | No | Submitter's detailed explanation |
| `status` | CharField (20) | No | `PENDING`, `RESOLVED_REMOVED`, `DISMISSED` |
| `admin_notes` | TextField | Yes | Notes recorded by platform moderator |
| `created_at` | DateTimeField | No | `auto_now_add=True` |
| `resolved_at` | DateTimeField | Yes | Timestamp when admin acted on the report |

---

## 3. Database Constraints & Integrity Rules

To protect against invalid states at the database engine level (independent of application code), the following SQL check constraints will be enforced:

1. **Non-Negative Available Quantity:**
   ```sql
   ALTER TABLE listings_foodlisting ADD CONSTRAINT chk_available_quantity_non_negative 
   CHECK (available_quantity >= 0);
   ```
2. **Available Cannot Exceed Total:**
   ```sql
   ALTER TABLE listings_foodlisting ADD CONSTRAINT chk_available_lte_total 
   CHECK (available_quantity <= total_quantity);
   ```
3. **Discounted Price Cannot Exceed Original Price:**
   ```sql
   ALTER TABLE listings_foodlisting ADD CONSTRAINT chk_discount_lte_original 
   CHECK (discounted_price <= original_price AND discounted_price >= 0);
   ```
4. **Valid Collection Window:**
   ```sql
   ALTER TABLE listings_foodlisting ADD CONSTRAINT chk_collection_window 
   CHECK (collection_end > collection_start);
   ```
5. **Positive Reservation Quantity:**
   ```sql
   ALTER TABLE reservations_reservation ADD CONSTRAINT chk_reservation_quantity_positive 
   CHECK (quantity_reserved > 0);
   ```

---

## 4. Query Optimization & Indexes

To ensure sub-100ms response times on discovery queries:

- **Composite Index for Active Feed:** `(status, collection_end)` — allows instant filtration of active unexpired posts.
- **Index for Neighborhood Filter:** `(neighborhood, status)` — optimizes local discovery by Ilorin districts.
- **Index for Category Filter:** `(category_id, status)`.
- **Index for Verification Code:** Unique B-Tree index on `reservations_reservation(verification_code)` for instantaneous pickup code validation.

