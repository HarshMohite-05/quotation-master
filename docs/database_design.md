# Nirmaan Quotation Master - Database Design Specification

This document details the database schema, relational structure, constraints, indexes, and storage design.

---

## 1. Schema Entity Relationship Architecture

```mermaid
erDiagram
    USERS ||--o{ QUOTATIONS : creates
    USERS ||--o{ REVISIONS : authors
    USERS ||--o{ AUDIT_LOGS : triggers
    CUSTOMERS ||--o{ PROJECTS : has
    CUSTOMERS ||--o{ QUOTATIONS : receives
    PROJECTS ||--o{ QUOTATIONS : pertains_to
    QUOTATIONS ||--|{ REVISIONS : contains
    REVISIONS ||--o{ QUOTATION_ITEMS : includes
    REVISIONS ||--o{ GENERATED_DOCUMENTS : produces
    QUOTATIONS ||--o{ NUMBER_RESERVATIONS : generates

    USERS {
        int id PK
        string employee_id UK
        string email UK
        string password_hash
        string name
        string role
        boolean is_active
        datetime last_login
        datetime created_at
        datetime updated_at
    }

    CUSTOMERS {
        int id PK
        string company_name
        string contact_person
        string email
        string phone
        string address
        string city
        string state
        string pincode
        string gstin
        text notes
        datetime created_at
        datetime updated_at
    }

    PROJECTS {
        int id PK
        int customer_id FK
        string name
        string site
        string city
        datetime created_at
    }

    QUOTATIONS {
        int id PK
        string quotation_number UK
        int customer_id FK
        int project_id FK
        string format
        string city
        string status
        int created_by_id FK
        datetime created_at
        datetime updated_at
    }

    REVISIONS {
        int id PK
        int quotation_id FK
        int revision_number
        string status
        decimal subtotal
        decimal tax_amount
        decimal round_off
        decimal grand_total
        json customer_snapshot
        json technical_specs
        json commercial_terms
        json agreement_terms
        json custom_sections
        string plant_image_path
        string signatory_name
        string signatory_designation
        string signatory_signature_path
        string seal_path
        int created_by_id FK
        datetime created_at
    }

    QUOTATION_ITEMS {
        int id PK
        int revision_id FK
        string item_type
        int sort_order
        string name
        text description
        string make
        string model
        decimal quantity
        string unit
        decimal rate
        decimal discount_pct
        decimal tax_pct
        decimal amount
        text remarks
    }

    NUMBER_RESERVATIONS {
        int id PK
        string financial_year
        string city
        int sequence_number
        string quotation_number UK
        datetime reserved_at
        int reserved_by_id FK
    }

    GENERATED_DOCUMENTS {
        int id PK
        int quotation_id FK
        int revision_id FK
        string document_type
        string filename
        string storage_path
        int file_size_bytes
        string checksum_sha256
        int generated_by_id FK
        datetime generated_at
    }

    AUDIT_LOGS {
        int id PK
        int user_id FK
        string action
        string target_type
        string target_id
        json metadata_payload
        datetime timestamp
    }
```

---

## 2. Table Specifications & Indexes

### 2.1 `users`
- Stores employee profiles, roles, and cryptographic hashes.
- Indexes: `ix_users_employee_id` (Unique), `ix_users_email` (Unique).
- Fields: `id`, `employee_id`, `email`, `password_hash`, `name`, `role`, `is_active`, `failed_attempts`, `locked_until`, `created_at`, `updated_at`.

### 2.2 `customers`
- Reusable customer repository preventing duplicate company entries.
- Indexes: `ix_customers_company_name`, `ix_customers_email`.
- Fields: `id`, `company_name`, `contact_person`, `email`, `phone`, `address`, `city`, `state`, `pincode`, `gstin`, `notes`, `created_at`, `updated_at`.

### 2.3 `quotations`
- Master entity for every quotation. Holds global identity, format, city, and status.
- Indexes: `ix_quotations_number` (Unique), `ix_quotations_customer_id`, `ix_quotations_city`, `ix_quotations_status`.

### 2.4 `revisions`
- Append-only snapshot of a quotation version.
- Indexes: `ix_revisions_quotation_id`, `ix_revisions_number`.
- Unique constraint: `(quotation_id, revision_number)`.
- Critical snapshots: Stores JSON blobs of customer data, technical attributes, terms, and office branding so historical revisions remain permanently reproducible.

### 2.5 `quotation_items`
- Line items linked to a specific revision.
- Supports both `EQUIPMENT` items (specs, make, model, quantity, unit) and `PRICING` items (rates, discounts, taxes, amounts).
- Indexes: `ix_quotation_items_revision_id`.

### 2.6 `number_reservations`
- Concurrency-safe sequence reservation tracking Indian FY and city codes.
- Unique constraint: `(financial_year, city, sequence_number)`.

### 2.7 `generated_documents`
- Registry of exported .docx and .pdf files with SHA-256 integrity checksums and storage paths.

### 2.8 `audit_logs`
- Append-only ledger recording all security and business events (logins, creates, edits, exports, admin changes).

---

## 3. Migration and Compatibility Layer

The database connection layer (`database/connection.py`) provides:
1. Seamless support for both SQLite (`sqlite:///storage/nirmaan.db`) and PostgreSQL (`postgresql+psycopg://...`).
2. Automatic startup table creation via `Base.metadata.create_all(engine)`.
3. Safe dynamic schema evolution: inspects existing tables on startup and automatically adds missing columns without data loss or dropping tables.
