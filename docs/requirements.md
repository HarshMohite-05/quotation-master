# Nirmaan Quotation Master - Requirements Specification

**Organization**: Nirmaan WaterTech Solutions Pvt. Ltd.  
**Domain**: Industrial Water Treatment & Process Engineering  
**Application**: Nirmaan Quotation Master  
**Version**: 1.0.0 (Production Architecture)

---

## 1. Executive Summary & Business Context

Nirmaan WaterTech Solutions Pvt. Ltd. delivers custom industrial water-treatment systems across India, including Reverse Osmosis (RO) plants, Demineralization (DM) plants, Ultrafiltration (UF) systems, Water Softeners, Effluent Treatment Plants (ETP), Sewage Treatment Plants (STP), and specialized chemical dosing systems.

Sales engineers and directors formulate complex technical proposals that incorporate:
- Customer requirements and design parameters
- Multi-component equipment schedules (pumps, pressure vessels, membranes, instruments, piping)
- Precise scopes of supply, inclusions, and exclusions
- Commercial pricing structures with GST and terms of delivery/payment
- Plant layout renderings, office branding, authorized signatures, and official seals

The primary objective of **Nirmaan Quotation Master** is to eliminate fragmented, error-prone manual Word/Excel editing by providing a unified, auditable, role-based document automation platform.

---

## 2. Core Functional Requirements

### 2.1 Employee Authentication & Role-Based Access Control (RBAC)
1. **Identifier Authentication**: Support authentication via unique Employee ID (e.g., `EMP001`) or verified corporate email address (`name@nirmaanwatertech.com`).
2. **Password Cryptography**: Store passwords using standard `bcrypt` hashing with salt rounds. Never log or store plain-text passwords.
3. **Account Security**:
   - Limit consecutive failed login attempts (maximum 5 before 15-minute lockout).
   - Temporary password setup and secure token-based reset workflows.
   - Session invalidation upon logout or credential alteration.
4. **Roles**:
   - **Admin**: Full authority over employee roster, master templates, office seals, signatures, plant image catalog, master commercial terms, audit trails, and quotation registry.
   - **Director**: Organization-wide view of all quotations, approval authority, revision creation, and export privileges.
   - **Sales / Employee**: Creation, editing, draft-saving, duplication, and document generation for quotations within assigned scope.

### 2.2 City Selection & Branch Branding
Every quotation belongs to either the **Mumbai** or **Ahmedabad** operating branch:
- **Mumbai**:
  - Registered Template: `templates/mumbai/base.docx` (derived from official Nirmaan Mumbai letterhead)
  - Registered Seal: `assets/seals/mumbai.png`
  - Registered Office: Nirmaan WaterTech Solutions Pvt. Ltd., Mumbai Office
- **Ahmedabad**:
  - Registered Template: `templates/ahmedabad/base.docx` (derived from official Nirmaan Ahmedabad letterhead)
  - Registered Seal: `assets/seals/ahmedabad.png`
  - Registered Office: Nirmaan WaterTech Solutions Pvt. Ltd., Ahmedabad Office

### 2.3 Three Standardized Quotation Formats
1. **Plant & Equipment (Format 1)**:
   - Primary flow for capital equipment (RO, DM, UF, Softeners, ETP/STP).
   - Ingestion and extraction of vendor proposals (PDF, DOCX, PNG/JPG).
   - Structured equipment table with technical attributes (make, model, specs, capacity, MOC).
   - Scopes of supply (mechanical, civil, electrical, customer scope).
   - Plant rendering integration from verified catalog or secure upload.
   - Manual entry of sales rates (vendor costs are never converted into customer prices automatically).
2. **Miscellaneous (Format 2)**:
   - Built from scratch for consumables, chemicals, replacement membranes, ion-exchange resins, dosing pumps, and spare parts.
   - Flexible line items with unit rates, discounts, and GST calculation.
   - Dynamic custom technical notes and scope clarifications.
3. **Commercial (Format 3)**:
   - Direct-entry quotation for turnkey contracts, lump-sum packages, or service AMCs.
   - Comprehensive project overview, technical brief, structured commercial milestone terms, and warranty coverage.

### 2.4 Quotation Numbering & Financial Year Mechanics
1. **Numbering Format**:
   - `NWT/{CITY_CODE}/{FINANCIAL_YEAR}/{SEQUENCE:04d}` (e.g., `NWT/MUM/2026-27/0001`).
2. **Indian Financial Year (FY)**:
   - Runs from April 1 through March 31.
   - For example: Date `06-Oct-2026` resolves to FY `2026-27`. Date `15-Feb-2027` resolves to FY `2026-27`. Date `01-Apr-2027` resolves to FY `2027-28`.
3. **Concurrency Safety & Reservation**:
   - Sequence generated via atomic database records (`number_reservations`) to guarantee zero gaps and zero duplicates under concurrent load.
   - Revisions maintain the same base quotation number and increment revision suffixes (e.g., `R0`, `R1`, `R2`).

### 2.5 Revision Control & Snapshot Immutability
1. Revisions are strictly append-only; historical versions are never overwritten.
2. Each revision captures an immutable JSON snapshot of customer details, technical specifications, equipment lines, commercial line items, terms, and office branding.
3. Users can compare revisions side-by-side and regenerate documents from any historical revision.

### 2.6 Deterministic Financial Calculations
1. **Precision**: All calculations use Python's `Decimal` with rounding mode `ROUND_HALF_UP` to prevent floating-point inaccuracies.
2. **Calculation Pipeline**:
   - Item Amount = $\text{Quantity} \times \text{Rate} \times (1 - \frac{\text{Discount \%}}{100})$
   - Subtotal = $\sum \text{Item Amounts}$
   - Tax Amount = $\sum (\text{Item Amount} \times \frac{\text{GST \%}}{100})$
   - Round-off Adjustment = Difference to nearest whole integer rupee.
   - Grand Total = Subtotal + Tax Amount + Round-off Adjustment.
3. **Indian Currency Presentation**:
   - Indian lakhs/crores formatting (e.g., `₹ 12,50,000.00`).
   - Deterministic Amount-in-Words generator (e.g., "Rupees Twelve Lakh Fifty Thousand Only").

### 2.7 Document Ingestion & Optical Character Recognition (OCR)
1. **Multi-Format Ingestion**: Supports selectable-text PDFs, scanned PDFs, Microsoft Word (.docx), and high-resolution images (.jpg, .jpeg, .png).
2. **Heuristic & OCR Fallback**:
   - Direct PyMuPDF text extraction is attempted first.
   - If selectable text is minimal, image OCR via PyTesseract is executed.
   - Graceful degradation: If Tesseract binary is absent on the host environment, extraction falls back smoothly to text extraction without crashing.
3. **Field Mapping & Source Tracking**:
   - Extracts plant capacity, flow rate, operating pressures, raw water quality parameters, and structured equipment records.
   - Tracks source document, page number, extraction method, confidence level, and source snippets.
   - Vendor pricing is explicitly filtered out to avoid contaminating sales proposals.
4. **Pre-Editor Review**: User reviews all extracted fields with Accept / Edit / Reject controls prior to populating the quotation editor.

### 2.8 AI-Assisted Enhancement (Optional / Graceful Degradation)
1. Supported via Groq API (default model: `openai/gpt-oss-20b`).
2. **Language Improvement**: Proposes professional, grammatically refined industrial wording for technical scopes while preserving numbers, units, and equipment makes.
3. **Quotation Audit**: Scans for missing technical specifications, unusual tax percentages, empty scopes, or inconsistencies.
4. **Zero-Lockout Guarantee**: If `GROQ_API_KEY` is not configured or network issues occur, all AI features fail silently with friendly UI notices, allowing normal workflow to proceed uninterrupted.

### 2.9 Document Generation & Export
1. **Word Generation (.docx)**:
   - Injects dynamic tables, paragraphs, scope sections, plant renders, seals, and signatories into the official company letterhead.
   - Preserves original header, footer, corporate logo, typography, margins, and page layouts.
2. **PDF Generation (.pdf)**:
   - Converts DOCX to PDF using headless LibreOffice (`soffice --headless --convert-to pdf`).
   - If LibreOffice is not installed, DOCX export remains fully operational and an informative prompt is provided.
3. **Consistent Context**:
   - The same canonical document context (`DocumentContext`) drives UI Previews, DOCX generation, and PDF generation.

---

## 3. Non-Functional Requirements

| Metric / Dimension | Specification |
| :--- | :--- |
| **Language & Runtime** | Python 3.9+ / Python 3.11+ |
| **User Interface** | Streamlit with customized CSS, responsive sidebar, dialogs, and tabs |
| **Database Support** | Dual-mode: SQLite (local development) and PostgreSQL (production) via SQLAlchemy |
| **Storage Architecture** | Abstract storage provider (Local filesystem default, extensible to AWS S3/Azure Blob) |
| **Audit Compliance** | Full audit logging for authentication, quotation drafting, revisions, exports, and administration |
| **Security Standard** | OWASP Top 10 compliance: bcrypt hashing, CSRF tokens in Streamlit, strict input validation, parameterized queries |
| **Performance** | DOCX generation < 1.5s, PDF conversion < 3.0s, database queries < 100ms |
