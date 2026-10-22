# FoodBridge Ilorin (Technical Blueprint & Architectural Plan)

FoodBridge Ilorin is a food-sharing and redistribution platform designed for Ilorin, Kwara State, Nigeria. It connects businesses, farmers, and households with surplus food to potential buyers (at steep discounts) and recipients/charities (free donations), drastically reducing avoidable food waste while tackling food insecurity.

---

## 📚 Architectural & Planning Documentation Suite

All planning deliverables have been prepared and organized inside the [`docs/`](file:///home/mubarak/Desktop/foodBridge/docs/) directory:

1. [**01_PRODUCT_REQUIREMENTS_DOCUMENT.md**](file:///home/mubarak/Desktop/foodBridge/docs/01_PRODUCT_REQUIREMENTS_DOCUMENT.md)
   - Vision, problem statement in Ilorin, local personas (Mandate/Ipata traders, bakeries, Unilorin students, NGOs), user journeys, and core KPIs.
2. [**02_MVP_FEATURE_SPECIFICATION.md**](file:///home/mubarak/Desktop/foodBridge/docs/02_MVP_FEATURE_SPECIFICATION.md)
   - Detailed MoSCoW prioritization, functional feature definitions, boundary conditions, and explicit exclusions (e.g., self-collection vs delivery).
3. [**03_SYSTEM_ARCHITECTURE.md**](file:///home/mubarak/Desktop/foodBridge/docs/03_SYSTEM_ARCHITECTURE.md)
   - Architectural assessment of the Python/Django/PostgreSQL stack, modular app breakdown (`accounts`, `listings`, `reservations`, `moderation`, `impact`), Service Layer design, image compression pipeline, and background jobs.
4. [**04_DATABASE_DESIGN_AND_ERD.md**](file:///home/mubarak/Desktop/foodBridge/docs/04_DATABASE_DESIGN_AND_ERD.md)
   - Complete Mermaid Entity-Relationship Diagram (ERD), full schema definitions, field data types, check constraints, and performance indexes.
5. [**05_BUSINESS_RULES.md**](file:///home/mubarak/Desktop/foodBridge/docs/05_BUSINESS_RULES.md)
   - Concurrency and quantity management rules, listing & reservation state machines, verification PIN handshake, cancellation & restocking, and impact formulas.
6. [**06_SECURITY_AND_RISK_ASSESSMENT.md**](file:///home/mubarak/Desktop/foodBridge/docs/06_SECURITY_AND_RISK_ASSESSMENT.md)
   - STRIDE threat modeling, food safety and legal disclaimers, address & phone number privacy firewalls, EXIF metadata stripping, and race-condition defenses.
7. [**07_PHASED_IMPLEMENTATION_PLAN.md**](file:///home/mubarak/Desktop/foodBridge/docs/07_PHASED_IMPLEMENTATION_PLAN.md)
   - 9 incremental, verifiable phases (Phase 0 to Phase 8) with explicit deliverables and verification gates.
8. [**08_TESTING_STRATEGY.md**](file:///home/mubarak/Desktop/foodBridge/docs/08_TESTING_STRATEGY.md)
   - Testing pyramid, automated concurrency tests, authorization test cases, lifecycle testing, and QA standards.
9. [**09_UNRESOLVED_QUESTIONS_AND_ASSUMPTIONS.md**](file:///home/mubarak/Desktop/foodBridge/docs/09_UNRESOLVED_QUESTIONS_AND_ASSUMPTIONS.md)
   - Operational assumptions (cash/transfer on pickup, landmark-based navigation) and key questions for stakeholder review.

---

## 🛠️ Technology Stack Evaluation

| Technology | Role | Justification |
| :--- | :--- | :--- |
| **Python 3.12** | Core Language | Robust, readable, high developer velocity for solo intermediate Python developers. |
| **Django 5.x** | Web Framework | Batteries-included: battle-tested session authentication, ORM with atomic transactions & row locking, CSRF/XSS protection, and admin panel for moderation. |
| **PostgreSQL 16** | Database | ACID-compliant, robust row-level locking (`SELECT ... FOR UPDATE`), partial indexes (SQLite supported for friction-free local dev). |
| **HTML5 / CSS / JS** | Presentation | Server-rendered templates (SSR) for sub-second page loads on Nigerian 3G mobile networks, styled with responsive mobile-first CSS and lightweight progressive JS. |
| **Git & GitHub** | Version Control | Clean commit history, branch isolation, and open-source readiness. |

---

## 🚀 Quickstart & Development Commands

### 1. Activate Environment & Run Migrations
```bash
# Apply all database migrations
./venv/bin/python manage.py migrate

# Seed approved food categories
./venv/bin/python manage.py seed_initial_data

# Populate realistic Ilorin test fixtures (farmers, bakeries, students, listings)
./venv/bin/python manage.py populate_sample_data
```

### 2. Run the Development Server
```bash
./venv/bin/python manage.py runserver
```
Visit `http://127.0.0.1:8000/` in your browser.

### 3. Demo Credentials
| Account Role | Email Address | Password |
| :--- | :--- | :--- |
| **Platform Administrator** | `admin@foodbridge.ng` | `AdminPass123!` |
| **Commercial Bakery (Fate)** | `fate.bakery@foodbridge.ng` | `Password123!` |
| **Wholesale Farmer (Mandate)** | `mandate.farmer@foodbridge.ng` | `Password123!` |
| **Student Recipient (Tanke)** | `student.ali@foodbridge.ng` | `Password123!` |
| **Charity / Orphanage (NGO)** | `hope.orphanage@foodbridge.ng` | `Password123!` |

### 4. Run Automated Test Suite
```bash
# Run all 28 automated tests
./venv/bin/python manage.py test

# Run tests for specific modules
./venv/bin/python manage.py test apps.core
./venv/bin/python manage.py test apps.accounts
./venv/bin/python manage.py test apps.listings
./venv/bin/python manage.py test apps.reservations
./venv/bin/python manage.py test apps.moderation
./venv/bin/python manage.py test apps.impact
```

### 5. Run Scheduled Expiration Sweeper
```bash
./venv/bin/python manage.py expire_stale_listings
```

### 6. Production Readiness Audit
```bash
DJANGO_ENV=production ./venv/bin/python manage.py check --deploy
```

---

## 🚦 Implementation Status
**MVP Complete & Verified:** 28 automated tests passing, 0 deployment warnings in production mode.


# foodBridge
