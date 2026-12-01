# Nirmaan Quotation Master - System Workflows

This document details the operational workflows implemented across the application lifecycle.

---

## Workflow 1: Authentication & Session Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor User as Employee / Admin
    participant UI as Streamlit Login Screen
    participant Auth as AuthenticationService
    participant Repo as UserRepository
    participant Audit as AuditLogService

    User->>UI: Enters Employee ID/Email + Password
    UI->>Auth: authenticate(identifier, password)
    Auth->>Repo: get_by_identifier(identifier)
    Repo-->>Auth: User record (with bcrypt hash)
    alt Account is Locked / Inactive
        Auth-->>UI: Deny access (Account inactive or locked)
    else Password matches bcrypt check
        Auth->>Repo: reset_failed_attempts()
        Auth->>Audit: log_action("USER_LOGIN_SUCCESS")
        Auth-->>UI: Session established (user dict in st.session_state)
        UI->>User: Redirect to Dashboard
    else Password invalid
        Auth->>Repo: increment_failed_attempts()
        Auth->>Audit: log_action("USER_LOGIN_FAILED")
        Auth-->>UI: Error notification ("Invalid credentials")
    end
```

---

## Workflow 2: Plant & Equipment Quotation (With Ingestion & Review)

```mermaid
flowchart TD
    A[Start: New Quotation] --> B[Select Format: Plant & Equipment]
    B --> C[Select City: Mumbai / Ahmedabad]
    C --> D[Upload Vendor Document: PDF / DOCX / Image]
    D --> E[File Validation: Extension, MIME, Size <= 25MB]
    E --> F[Extraction Pipeline]
    F --> F1{Document Type}
    F1 -->|DOCX| G1[DocxReader]
    F1 -->|Selectable PDF| G2[PdfReader]
    F1 -->|Scanned PDF / Image| G3[OcrReader - Tesseract]
    G1 --> H[Field Mapper & Extraction Rules]
    G2 --> H
    G3 --> H
    H --> I[Source Tracker: Confidence, Page, Snippet]
    I --> J[Extraction Review Screen]
    J --> K[User Reviews: Accept, Edit, or Reject Fields]
    K --> L[Populate Quotation Editor]
    L --> M[Select / Create Customer Record]
    M --> N[Review Plant Specifications & Parameters]
    N --> O[Select Plant Layout Image from Catalog / Upload]
    O --> P[Edit Equipment Schedule: Specs, Make, Model, Qty]
    P --> Q[Review Scope: Supply, Inclusions, Exclusions, Customer Scope]
    Q --> R[Enter Commercial Selling Prices Manually]
    R --> S[Deterministic Python Calculation Engine]
    S --> T[Select Commercial & SOP Terms]
    T --> U[Save Draft: Persisted to Database]
    U --> V[Preview Document Context]
    V --> W[Generate Final DOCX & PDF via LibreOffice]
    W --> X[Download and Archive to Quotation History]
```

---

## Workflow 3: Miscellaneous & Commercial Quotation Creation

1. **Miscellaneous Quotation (Format 2)**:
   - User navigates to New Quotation $\rightarrow$ Miscellaneous.
   - Selects Branch City (Mumbai or Ahmedabad).
   - Selects an existing customer from the database or registers a new customer record.
   - Adds multiple consumable or component line items (membranes, resins, pumps, chemicals, spare parts).
   - Specifies Quantity, Unit, Rate, Discount %, and GST %.
   - Adds optional custom sections (e.g., Technical Clarifications, Warranty Notes).
   - Selects standard commercial terms from configuration.
   - Saves draft $\rightarrow$ Generates DOCX/PDF with the selected city template and seal.

2. **Commercial Quotation (Format 3)**:
   - User navigates to New Quotation $\rightarrow$ Commercial.
   - Selects Branch City.
   - Enters customer details and brief project / plant overview.
   - Enters turnkey commercial milestone value or line-item schedule with GST.
   - Selects payment milestones, validity, warranty, delivery schedule, and exclusions.
   - Saves revision $\rightarrow$ Previews $\rightarrow$ Generates executive commercial quotation.

---

## Workflow 4: Revision Control & Quotation Duplication

```mermaid
stateDiagram-v2
    [*] --> Draft: User creates quotation
    Draft --> Under_Review: Submitted for review
    Under_Review --> Approved: Director/Admin approval
    Approved --> Generated: DOCX / PDF generated
    Generated --> Sent: Dispatched to customer

    Generated --> Revised: Create New Revision
    Revised --> Draft: New Revision (R1, R2, etc.)

    Generated --> Duplicated: Duplicate Quotation
    Duplicated --> Draft: New Base Quotation (New No., R0)
```

1. **New Revision Flow**:
   - The user opens an existing quotation revision in Quotation History.
   - Clicks **"Create Revision"**.
   - The system retrieves the latest revision's full snapshot, deep-copies its customer, items, terms, and custom sections, and writes a new revision record (`revision_number = current + 1`).
   - The base quotation number remains unchanged (e.g., `NWT/MUM/2026-27/0001` remains the base; revision increments from `R0` to `R1`).
   - Previous revisions remain permanently archived and unalterable.

2. **Duplicate Quotation Flow**:
   - User clicks **"Duplicate Quotation"**.
   - The system clones all technical and commercial content from the current revision.
   - An entirely new base quotation number is atomically reserved from `number_reservations` for the active financial year.
   - Revision counter resets to `0` (`R0`), and status resets to `Draft`.
   - Historical audit logs are not duplicated; a new audit record for quotation creation is registered.

---

## Workflow 5: Document Generation Engine

```mermaid
flowchart LR
    A[Persisted Revision Record] --> B[Document Context Builder]
    B --> C[Template Resolver: City & Manifest]
    C --> D[Base Word Template .docx]
    D --> E[Document Builder Pipeline]
    E --> E1[Cover & Metadata Section]
    E --> E2[Technical Specifications Section]
    E --> E3[Plant Image Integration]
    E --> E4[Structured Equipment Table]
    E --> E5[Scope of Supply & Exclusions]
    E --> E6[Commercial Pricing Table with GST]
    E --> E7[Commercial & Agreement Terms]
    E --> E8[Custom Sections]
    E --> E9[Signatory Block & City Seal]
    E --> F[Generated Clean DOCX]
    F --> G{LibreOffice Headless Available?}
    G -->|Yes| H[Convert to High-Fidelity PDF]
    G -->|No| I[Inform User & Offer Full DOCX Export]
    H --> J[Store File via Storage Service]
    I --> J
    J --> K[Record in GeneratedDocuments Registry]
```
