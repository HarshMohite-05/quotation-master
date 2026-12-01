# Nirmaan Quotation Master - Field Mapping Specification

This document details how data is ingested, extracted from vendor documents, normalized into internal schemas, and populated into quotation revisions.

---

## 1. Extraction Pipeline Architecture

Vendor documents arrive in diverse formats:
- Engineering proposal PDFs (vector text)
- Scanned technical drawings & specification sheets (raster images)
- Equipment manufacturer Word documents (.docx)
- Equipment photographs and nameplates (.jpg, .png)

The extraction engine processes input through five discrete layers:
1. **File Validation Layer**: Enforces file extensions (.pdf, .docx, .png, .jpg, .jpeg) and size limitations ($\le 25\text{MB}$).
2. **Reader Layer**:
   - `DocxReader`: Extracts paragraphs, bullet points, and multi-row tables using `python-docx`.
   - `PdfReader`: Extracts textual streams, page indexes, and table bounding boxes using `PyMuPDF` (`fitz`).
   - `OcrReader`: Performs optical character recognition via `pytesseract` and `Pillow`, with automatic orientation checks.
3. **Field Mapper**: Applies regular expressions and heuristic token extractors governed by `extraction/rules/plant_equipment.yaml`.
4. **Source Tracker**: Associates every extracted value with:
   - Source document path
   - Page number (1-indexed)
   - Method (`TEXT_EXTRACTION` vs `OCR`)
   - Confidence score ($0.0 \dots 1.0$)
   - Contextual raw snippet
5. **Human-in-the-Loop Review Screen**: Every field is surfaced with its confidence badge for user confirmation.

---

## 2. Ingestion & Extraction Field Schema

| Domain | Extracted Field | Target Model Attribute | Extraction Strategy | Rules & Filters |
| :--- | :--- | :--- | :--- | :--- |
| **Customer** | Company Name | `Customer.company_name` | Header pattern matching | Skips vendor header names |
| | Contact Person | `Customer.contact_person` | Token `Kind Attn:`, `Contact:` | Minimum 3 characters |
| | Email | `Customer.email` | RFC 5322 Email regex | Excludes vendor contact emails |
| | Phone Number | `Customer.phone` | Indian mobile / landline regex | Excludes vendor helpline |
| | Site Location / City | `Customer.city` / `Project.site` | Regex `(?:Site Location\|City)` | Strips delimiter prefixes |
| **Plant Spec** | Plant Name / Type | `technical_specs.plant_name` | Keyword classifier (RO, DM, UF, Softener) | Standardizes water acronyms |
| | Capacity | `technical_specs.capacity` | Regex `(?i)capacity\s*[:\-]?\s*([0-9.,]+\s*(?:m3/hr\|kld\|lph))` | Normalizes units |
| | Flow Rate | `technical_specs.flow_rate` | Regex `(?i)flow\s*(?:rate)?\s*[:\-]?\s*([0-9.,]+\s*(?:m3/hr\|lph))` | Captures numeric + unit |
| | Operating Pressure | `technical_specs.operating_pressure` | Regex `(?i)(?:operating\s*)?pressure\s*[:\-]?\s*([0-9.,]+\s*(?:bar\|kg/cm2\|psi))` | Strips trailing punctuation |
| | Material (MOC) | `technical_specs.moc` | Pattern `SS304`, `SS316`, `FRP`, `MSRL` | Maps to standard MOC codes |
| **Equipment** | Equipment Name | `QuotationItem.name` | Table Column "Item" / "Equipment" | Excludes header rows |
| | Description / Specs | `QuotationItem.description` | Table Column "Description" / "Spec" | Multi-line text preserved |
| | Make / Manufacturer | `QuotationItem.make` | Table Column "Make" (e.g., Grundfos, Pentair) | Matched against catalog makes |
| | Model Number | `QuotationItem.model` | Table Column "Model" | Preserves alphanumeric IDs |
| | Quantity | `QuotationItem.quantity` | Table Column "Qty" / "Quantity" | Coerced to Decimal $\ge 1$ |
| | Unit of Measure | `QuotationItem.unit` | Table Column "Unit" (Nos, Set, Lot, Mtr) | Defaults to "Nos" |
| **Scope** | Scope of Supply | `technical_specs.scope_of_supply` | Section header "Scope of Supply" | Multi-paragraph capture |
| | Inclusions | `technical_specs.inclusions` | Section header "Inclusions" | Bullet points captured |
| | Exclusions | `technical_specs.exclusions` | Section header "Exclusions" | Standard exclusions flagged |
| | Customer Scope | `technical_specs.customer_scope` | Section header "Client / Customer Scope" | Civil/power provisions |

---

## 3. Strict Boundary Rules & Isolation Policies

> [!IMPORTANT]
> **Vendor Cost Isolation Rule**:
> Under no circumstances does the extraction engine transfer vendor rates or pricing into customer quotations.
> 
> Vendor quotations reflect *cost prices* or sub-contractor estimates. Nirmaan selling rates must always be entered and reviewed directly by authorized Nirmaan sales engineers to safeguard profit margins and commercial integrity.

### Forbidden Data Import List
The following fields are strictly detected and prevented from contaminating customer quotation outputs:
1. **Vendor Letterheads & Legal Identities**: Vendor names, logos, registered addresses, and corporate identification numbers.
2. **Vendor Quotation Reference**: Vendor reference codes, internal project codes, and delivery terms.
3. **Vendor Banking Details**: Bank account numbers, IFSC codes, SWIFT codes, and UPI handles.
4. **Vendor GSTIN**: Vendor tax identification numbers.
5. **Vendor Purchase Rates**: Subtotal values, unit buy prices, supplier discounts, and supplier margins.
