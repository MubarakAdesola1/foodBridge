# FoodBridge Ilorin: Proposed System Architecture

**Document Version:** 1.0.0  
**Architect:** Lead Software Architect  
**Technology Stack:** Python 3.12, Django 5.x, PostgreSQL, HTML5 / CSS3 / JavaScript  

---

## 1. Technical Stack Evaluation

The user's proposed stack:
- **Language:** Python (3.12+)
- **Backend Framework:** Django (5.x LTS)
- **Database:** PostgreSQL (with SQLite compatibility for local dev zero-dependency bootstrap)
- **Frontend:** HTML5, CSS3, JavaScript (Server-Rendered Django Templates + Modern CSS / Tailwind or Bootstrap 5 + Vanilla JS / Alpine.js)
- **Version Control:** Git and GitHub

### 1.1 Appropriateness Analysis

| Component | Assessment | Key Strengths for FoodBridge Ilorin | Potential Concerns & Architectural Mitigations |
| :--- | :--- | :--- | :--- |
| **Python 3.12** | **Highly Appropriate** | Clean syntax, vast ecosystem, high productivity for a solo developer with intermediate Python knowledge. | Slightly higher memory footprint than compiled languages. *Mitigation: Python 3.12 has significant speed and memory optimizations.* |
| **Django 5.x** | **Optimal Choice** | Batteries-included philosophy: battle-tested session authentication, ORM with atomic transaction and row-locking support, built-in CSRF/XSS protection, and an auto-generated admin dashboard for moderation. | Can become monolithic and tangled if business logic is stuffed into views. *Mitigation: Implement a modular app structure with a dedicated Service Layer.* |
| **PostgreSQL** | **Optimal Choice** | Enterprise-grade ACID compliance, robust support for row-level locks (`SELECT ... FOR UPDATE`), partial indexes, and JSONB for future extensibility. | Requires installation and service management. *Mitigation: Use SQLite for rapid initial prototyping and testing; seamlessly switch to PostgreSQL via `dj-database-url` for production and staging.* |
| **Server-Rendered Templates (SSR)** | **Superior to SPA (React/Vue)** | Rapid development velocity; zero API layer overhead; no state synchronization bugs between client and server; excellent SEO and fast First Contentful Paint (FCP) on low-end Nigerian mobile devices. | Page reloads for small interactions. *Mitigation: Use Alpine.js or HTMX / Vanilla JS for progressive enhancement (e.g., dynamic search, modal dialogs, copy-to-clipboard).* |
| **Tailwind CSS / Bootstrap 5** | **Highly Appropriate** | Rapid responsive design; mobile-friendly out-of-the-box; minimal custom CSS overhead. | CSS bundle size if not purged. *Mitigation: Use CDN or precompiled minimal bundle.* |

### 1.2 Decision on Frontend Architecture
> [!IMPORTANT]
> **Architectural Recommendation: Rejecting a Decoupled Single-Page App (SPA)**
> A separate React, Next.js, or Vue frontend would double the codebase size, require building a full Django REST Framework (DRF) API with JWT token rotation, introduce CORS headaches, and increase maintenance burden for a solo developer.
> 
> **Decision:** Use **Django Server-Side Templates with Progressive JavaScript Enhancement**. This delivers sub-second page loads on 3G mobile networks, simplifies authentication, and provides the fastest, most reliable path to a production-ready MVP.

---

## 2. System Architecture Diagram

```mermaid
flowchart TD
    subgraph ClientLayer ["Client Layer (Mobile Browser & Desktop)"]
        UserBrowser["User Mobile Browser\n(Responsive HTML5 / CSS3 / Vanilla JS)"]
    end

    subgraph WebServerLayer ["Reverse Proxy & Web Server"]
        Nginx["Nginx Reverse Proxy\n(SSL Termination & Static Proxy)"]
        Gunicorn["Gunicorn WSGI Application Server"]
    end

    subgraph DjangoApplication ["Django Modular Application"]
        CoreApp["core\n(Base Templates, Nav, Context)"]
        AccountsApp["accounts\n(Auth, Roles, Profiles)"]
        ListingsApp["listings\n(Surplus Posts, Filters, Images)"]
        ReservationsApp["reservations\n(Atomic Booking, PIN Code, Handshake)"]
        ModerationApp["moderation\n(Flags, Admin Queue, Disclaimers)"]
        ImpactApp["impact\n(Metrics, Aggregations, Reporting)"]
        
        ServiceLayer["Service Layer\n(Atomic Transactions & Concurrency Locks)"]
    end

    subgraph StorageLayer ["Persistence & Storage"]
        PostgresDB[("PostgreSQL 16 Database\n(ACID, Row-Level Locking)")]
        MediaStorage["Media Storage\n(Compressed Food Photos - Local / Cloud)"]
    end

    subgraph BackgroundTasks ["Scheduled Maintenance"]
        CronRunner["Management Commands / Cron\n(Expiry Sweeper & Timeout Monitor)"]
    end

    UserBrowser <-->|HTTPS / HTTP| Nginx
    Nginx <--> Gunicorn
    Gunicorn <--> CoreApp
    
    CoreApp --- AccountsApp
    CoreApp --- ListingsApp
    CoreApp --- ReservationsApp
    CoreApp --- ModerationApp
    CoreApp --- ImpactApp

    AccountsApp --> ServiceLayer
    ListingsApp --> ServiceLayer
    ReservationsApp --> ServiceLayer
    ModerationApp --> ServiceLayer
    ImpactApp --> ServiceLayer

    ServiceLayer <-->|SQL with Row Locks| PostgresDB
    ListingsApp -->|Pillow Compression| MediaStorage
    CronRunner -->|Periodic Invocation| ServiceLayer
```

---

## 3. Modular Django Application Decomposition

The project will be organized into focused, decoupled Django applications adhering to the **Single Responsibility Principle**:

```
foodbridge/
├── manage.py
├── foodbridge/                 # Project configuration root
│   ├── __init__.py
│   ├── asgi.py
│   ├── settings/
│   │   ├── __init__.py
│   │   ├── base.py             # Shared settings
│   │   ├── local.py            # Local development settings (SQLite/debug)
│   │   └── production.py       # Production settings (PostgreSQL, HTTPS, WhiteNoise)
│   ├── urls.py                 # Master URL router
│   └── wsgi.py
├── apps/
│   ├── accounts/               # Custom User, authentication, profile, roles
│   │   ├── models.py
│   │   ├── views.py
│   │   ├── forms.py
│   │   └── urls.py
│   ├── listings/               # Food items, photos, categories, discovery
│   │   ├── models.py
│   │   ├── services.py         # Listing creation, status updates
│   │   ├── views.py
│   │   ├── forms.py
│   │   └── urls.py
│   ├── reservations/           # Atomic booking, code generation, pickup handshake
│   │   ├── models.py
│   │   ├── services.py         # Concurrency locking, cancellation restocking
│   │   ├── views.py
│   │   └── urls.py
│   ├── moderation/             # Flagging, reporting, admin moderation tools
│   │   ├── models.py
│   │   ├── views.py
│   │   └── admin.py
│   ├── impact/                 # Community metrics calculation & public statistics
│   │   ├── models.py
│   │   ├── services.py
│   │   └── views.py
│   └── core/                   # Home view, static assets, base layouts
│       ├── views.py
│       └── context_processors.py
├── templates/                  # Server-rendered HTML templates
│   ├── base.html
│   ├── accounts/
│   ├── listings/
│   ├── reservations/
│   ├── moderation/
│   └── impact/
├── static/                     # CSS, JS, brand images
├── media/                      # Uploaded food listing photographs
├── docs/                       # Architectural and technical documentation
└── tests/                      # Project-wide and cross-app integration test suites
```

---

## 4. The Service Layer Pattern: Preventing "Fat Views" and "Fat Models"

For an intermediate Python developer, Django projects often fall into one of two anti-patterns:
1. **Fat Views:** Massive 200-line view functions with nested database transactions, validation, email sending, and redirect logic tangled together.
2. **Fat Models:** Bloated model classes containing business logic that touches multiple other models, creating circular imports and hard-to-test code.

### 4.1 Solution: Dedicated Service Modules
All critical multi-step business operations will live in dedicated `services.py` modules within each app:
- `apps.reservations.services.create_reservation(user, listing_id, quantity)`:
  - Opens `transaction.atomic()`.
  - Executes `FoodListing.objects.select_for_update().get(id=listing_id)`.
  - Validates availability and business rules.
  - Decrements `available_quantity`.
  - Generates unique Collection Verification Code.
  - Instantiates and saves `Reservation`.
  - Returns the reservation object or raises specific domain exceptions (e.g., `InsufficientQuantityError`, `ListingExpiredError`).
- `apps.reservations.services.complete_collection(reservation_id, user, verification_code)`:
  - Verifies ownership and code match.
  - Marks status as `COMPLETED`.
  - Logs timestamp and updates impact metrics.
- `apps.reservations.services.cancel_reservation(reservation_id, user, reason)`:
  - Opens `transaction.atomic()`.
  - Acquires lock on both reservation and related listing.
  - Increments `listing.available_quantity += reservation.quantity_reserved`.
  - Updates listing status back to `ACTIVE` if previously `FULLY_RESERVED`.
  - Marks reservation status `CANCELLED`.

This ensures that:
- Views stay under 20 lines of code (handling only HTTP request parsing and response rendering).
- Business logic can be unit-tested directly via standard Python test functions without simulating HTTP requests.

---

## 5. Media Asset Pipeline & Performance

Food photographs are critical for user trust in food redistribution, but uncompressed smartphone camera uploads (often 3MB – 8MB each) will cripple server bandwidth and load times on Nigerian mobile networks.

### 5.1 Image Processing Pipeline
1. Client-side HTML form accepts standard formats: `.jpg`, `.jpeg`, `.png`, `.webp`. Maximum client-side upload limit: 5MB.
2. Server-side validation inspects file magic bytes (MIME type check) to prevent malicious executable uploads.
3. Django model `save()` or service layer processes the image using **Pillow**:
   - Strips dangerous metadata (including EXIF geolocation data to protect household donor privacy).
   - Downsamples image dimensions to a maximum bounding box of $1000 \times 1000$ pixels.
   - Compresses JPEG quality to 80%, reducing average file size from 4MB to ~150KB.
4. Generates a thumbnail version ($300 \times 300\text{px}$) for the search results feed.

---

## 6. Background Scheduling & Expiration Workers

Food listings naturally expire when their collection deadline passes.
- A custom Django management command: `python manage.py expire_stale_listings`
  - Finds all `ACTIVE` listings where `collection_end_time < NOW()`.
  - Updates status to `EXPIRED`.
  - Finds all uncollected `PENDING` reservations past their deadline, marks them `EXPIRED`, and releases inventory.
- In development/MVP: Can be triggered via a Linux `cron` job every 15 minutes, or via a simple URL endpoint protected by a secret bearer token.
- Post-MVP: Seamlessly migration to Celery Beat or django-q when asynchronous workers are introduced.

