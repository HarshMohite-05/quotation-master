# Nirmaan Quotation Master - Template Specification

This document details the structure, styling conventions, dynamic token injection, and layout preservation rules for official Word (.docx) templates.

---

## 1. Base Template Structure

All quotations are rendered using one of two standardized base templates:
1. `templates/mumbai/base.docx` (Mumbai Branch)
2. `templates/ahmedabad/base.docx` (Ahmedabad Branch)

Each template maintains:
- **Header Section**: Embedded corporate logo (`assets/logos/nirmaan_logo.png`), branch company title, CIN, ISO certification marks, and corporate contact details.
- **Footer Section**: Branch office address, website (`www.nirmaanwatertech.com`), official email, and page numbering field (`PAGE` of `NUMPAGES`).
- **Margins**: Standard 0.75 in (top/bottom/left/right) with designated header/footer clearance.
- **Typography**: Primary typeface is **Calibri** or **Arial**; headings styled in **Calibri Bold** with corporate navy accents (`#1A365D`).

---

## 2. Template Manifest Specification

Each template directory contains a `manifest.yaml` file defining styling parameters and layout tokens:

```yaml
city: Mumbai
template_file: base.docx
margins:
  top_inches: 0.75
  bottom_inches: 0.75
  left_inches: 0.75
  right_inches: 0.75
header_logo: assets/logos/nirmaan_logo.png
default_seal: assets/seals/mumbai.png
styles:
  primary_color: "#1A365D"
  secondary_color: "#2B6CB0"
  table_header_bg: "#2B6CB0"
  table_header_text: "#FFFFFF"
  font_family: "Calibri"
  heading_1_size_pt: 16
  heading_2_size_pt: 13
  body_size_pt: 10.5
```

---

## 3. Dynamic Section Injection Order

The document builder (`documents/builder.py`) injects structured sections in a strict sequence:

1. **Cover & Metadata Block**:
   - Reference Number: `NWT/MUM/2026-27/0001 R0`
   - Quotation Date: Formatted as Indian business date (e.g., `06 October 2026`)
   - To Block: Customer Company Name, Kind Attn, Address, City, State, GSTIN
   - Subject: Standard quotation subject line
2. **Plant Overview & Technical Specifications (Plant & Equipment format)**:
   - Plant Name, Design Capacity, Flow Rate, Operating Pressure, MOC
   - Embedded Plant Layout Rendering (selected from `assets/plant_images/` or uploaded)
3. **Structured Equipment Schedule**:
   - 8-column formatted table with alternating row shading and column widths:
     1. Sr. No. (0.5 in)
     2. Equipment Name (1.5 in)
     3. Description & Specifications (2.2 in)
     4. Make (1.0 in)
     5. Model (0.8 in)
     6. Qty (0.5 in)
     7. Unit (0.5 in)
     8. Remarks (0.7 in)
4. **Scope of Supply**:
   - Scope of Supply breakdown
   - Mechanical & Electrical Inclusions
   - Standard Exclusions & Battery Limits
   - Customer Responsibility Scope
5. **Commercial Pricing Schedule**:
   - Line items table with Sr. No., Item, Description, Qty, Rate, Discount, Tax %, and Amount
   - Subtotal, GST calculation, Round-off adjustment, and Grand Total
   - Amount in words in bold
6. **Commercial Terms & Conditions**:
   - Price Basis, Payment Terms, Delivery Period, Validity, Warranty, Taxes & Duties
7. **Custom Technical Notes & Sections**:
   - Dynamically injected user notes (Process descriptions, civil foundation guidelines)
8. **Signoff Block**:
   - Corporate closing text: *"For Nirmaan WaterTech Solutions Pvt. Ltd."*
   - Signatory Name & Designation
   - Embedded Branch Seal Stamp (`assets/seals/mumbai.png` or `ahmedabad.png`)
   - Authorized Signature image if registered

---

## 4. Pagination & Page Break Rules

The pagination engine (`documents/pagination.py`) enforces strict formatting rules:
- **Heading Orphan Prevention**: Headings have `keep_with_next = True` to prevent headings from appearing at the bottom of a page without content.
- **Table Row Splitting Prevention**: Table rows have `cantSplit` enabled in XML to avoid breaking across pages mid-row.
- **Table Header Repeat**: Table header rows have `tblHeader` enabled to repeat automatically on subsequent pages.
- **Signatory Block Integrity**: The closing signature and stamp block is kept together on the final page without splitting across page boundaries.
