# Reference decisions and outstanding work

All five supplied DOCX/PDF references were read locally. No document was uploaded to an external service.

- Date alignment provisionally follows the manual sample (right); the SOP's text says left. Confirm with the company.
- Plant and Equipment contains cover, technical details/design parameters/water characteristics/assumptions, equipment/scope, a separate price page with repeated client identification, terms, approved agreement and signoff.
- Commercial follows its specific three-column price format and selected terms/signoff. Generic compulsory technical/agreement sections do not apply.
- Vendor ₹14,35,000 and Nirmaan ₹15,93,000 do not establish a markup formula. Oil & Grease Trap 2 versus 1, TN “90 to 10 ppm” versus “90 to 100 ppm”, and omission of “After UF” are review differences, not automatic corrections.
- New quotation defaults intentionally contain no fabricated technical facts, prices or signatory identities. Existing synthetic/demo assets and data are not evidence of company approval.
- Number reservations are company-wide per FY. Master serial and customer quotation count are distinct. Reserved gaps are retained.
- Verification is recorded, but generation/download remain available pending a confirmed blocking policy.

Outstanding before production acceptance:

1. Company-approved templates, seals, logo, signatory identities, plant images, office/tax/contact details, employee roster and fixed agreement text.
2. SMTP, PostgreSQL, AI credentials and durable storage deployment validation.
3. Every-page visual DOCX/PDF QA against the manual quotation, including long tables, image proportions and footer placement. The current generator is not claimed to be a faithful visual reproduction.
4. More robust source-table mapping (including nested tables and OCR table reconstruction), configurable rules UI, systematic source-versus-output difference reporting and exhaustive AI contractual/make/unit validation. Current regex overrides are configurable on disk and candidates require review.
5. Validate the implemented customer/FY/project Inward/Outward and Quotation Master PDF filing against the company’s final project conventions.
6. Validate the approved signatory/agreement admin screen and pricing reorder controls with actual company workflows.
7. Deployment load testing and global recovery throttling. Password-change session revocation and per-account recovery throttling are implemented.

These are acceptance gaps, not completed integrations. Existing documentation predating this audit may describe broader capabilities; README and validation.md are authoritative for this development pass.
