# Nirmaan Quotation Master - Standard Operating Procedure (SOP) Rules

This document specifies the business and technical rules codified from the Nirmaan WaterTech Solutions Standard Operating Procedure for quotation preparation and issuance.

---

## 1. Governance & Authority Matrix

| Activity | Sales Engineer | Senior Engineer | Director | System Admin |
| :--- | :---: | :---: | :---: | :---: |
| Draft New Quotation | Yes | Yes | Yes | Yes |
| Edit Draft Quotation | Yes (Assigned) | Yes (Assigned) | Yes (All) | Yes (All) |
| Save Draft & Revisions | Yes | Yes | Yes | Yes |
| Ingest Vendor Proposals | Yes | Yes | Yes | Yes |
| Duplicate Existing Quotation | Yes | Yes | Yes | Yes |
| Final Approval & Signoff | No | Yes | Yes | Yes |
| Export Word (.docx) & PDF | Yes (Draft/Official) | Yes | Yes | Yes |
| Master Template / Seal Management | No | No | No | Yes |
| User Roster & Account Administration | No | No | No | Yes |

---

## 2. City Selection & Branch Jurisdictions

1. **Mumbai Branch**:
   - Scope: Maharashtra, Goa, Southern States, International export inquiries.
   - Office Header/Footer: Mumbai corporate address, contact numbers, email domain `@nirmaanwatertech.com`.
   - Authorized Seal: Official Mumbai branch stamp.
   - Base Word Template: `templates/mumbai/base.docx`.
2. **Ahmedabad Branch**:
   - Scope: Gujarat, Rajasthan, Madhya Pradesh, Northern Industrial corridors.
   - Office Header/Footer: Ahmedabad corporate address, contact numbers, email domain `@nirmaanwatertech.com`.
   - Authorized Seal: Official Ahmedabad branch stamp.
   - Base Word Template: `templates/ahmedabad/base.docx`.

---

## 3. Quotation Numbering Protocol

1. **Format Schema**:
   $$\text{NWT} / \{\text{CITY}\} / \{\text{FINANCIAL\_YEAR}\} / \{\text{SEQUENCE:04d}\}$$
   - Prefix: `NWT` (Nirmaan WaterTech)
   - City Code: `MUM` for Mumbai; `AHM` for Ahmedabad.
   - Financial Year: `YYYY-(YY+1)` governed by Indian April 1 - March 31 rollover (e.g., `2026-27`).
   - Sequence: 4-digit sequential integer starting from `0001` each financial year per city.
2. **Revision Suffixes**:
   - Original proposal: `NWT/MUM/2026-27/0001 R0`
   - First revision: `NWT/MUM/2026-27/0001 R1`
   - Second revision: `NWT/MUM/2026-27/0001 R2`
   - *Rule*: Base number remains fixed across all revisions of a quotation.

---

## 4. Financial Calculations & Tax Compliance

1. **Deterministic Rounding**: All currency calculations are executed using `decimal.Decimal` with standard banking rounding (`ROUND_HALF_UP`). Floating-point arithmetic is strictly forbidden.
2. **Goods and Services Tax (GST)**:
   - Default GST on industrial water treatment plants: **18%**.
   - Spares, chemicals, and specialized components: User-selectable rates: **0%, 5%, 12%, 18%, 28%**.
   - Tax amount is calculated per line item and aggregated into total GST payable.
3. **Round-off Adjustment**:
   - Net payable is rounded to the nearest integer rupee.
   - The adjustment difference ($\pm \text{₹ 0.xx}$) is explicitly tracked on the commercial summary.
4. **Amount in Words**:
   - Must appear on every official quotation in Indian numbering format:
   - Example: `₹ 18,45,000.00` $\rightarrow$ "Rupees Eighteen Lakh Forty Five Thousand Only".

---

## 5. Commercial Terms & Standard Disclaimers

Every proposal must contain standardized, approved commercial terms:
1. **Price Basis**: Ex-works factory / site delivery basis.
2. **Taxes & Duties**: GST extra at actuals as applicable at the time of dispatch.
3. **Payment Terms**: Standard default is 40% advance along with purchase order, 50% against proforma invoice prior to dispatch, and 10% after successful commissioning or 30 days from delivery.
4. **Delivery Period**: 4 to 6 weeks from receipt of technically and commercially clear purchase order and advance payment.
5. **Validity**: Strictly 30 days from the date of quotation.
6. **Warranty**: 12 months from the date of commissioning or 18 months from the date of dispatch, whichever is earlier, against manufacturing defects.
7. **Exclusions**:
   - Civil foundation and raw water storage tanks.
   - Main power supply cabling up to Nirmaan control panel.
   - Treated water distribution network beyond plant battery limit.
   - Drain trenching and effluent disposal channels.
   - Raw water and electricity required during erection and commissioning.
