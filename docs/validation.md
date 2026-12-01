# Validation record — 6 October 2026

Runtime: installed CPython 3.12.13, `.venv312`, dependencies locked in `requirements.lock.txt`.

Executed successfully:

- `python -m pytest -q --disable-warnings`: 34 tests passed. Remaining warnings concern existing naive UTC timestamp calls; they are not test failures.
- Python compilation of application modules and source-copy output.
- Streamlit AppTest: login page and authenticated Plant and Equipment, Miscellaneous and Commercial editor screens. Synthetic account and isolated smoke configuration used. These checks cover screen execution, not exhaustive browser interaction.
- Supplied vendor DOCX direct extraction: capacity candidate `130 m3/day`, 22 equipment candidates. Civil scope is extracted separately. Full source text and source tables remain available for review.
- Real local Tesseract 5.5.3 image OCR: synthetic text `Capacity 130 KLD; Quantity 2`, confidence approximately 0.946. Tesseract was installed locally. Mixed PDF routing is unit-tested with an OCR mock; scanned/mixed real vendor PDFs remain to be tested.
- Source-copy allowlist script created `/tmp/nirmaan-public-source-final-20261006`; no databases, secrets, uploaded documents, company templates/seals or virtual environments were copied. Nothing was published.

Automated checks include email/employee-ID login, failed-login lockout, password rules, hashed recovery tokens, expiry/reuse, rejection of identity-only initial password setup, employee/admin/director permissions, cross-user isolation, FY boundaries, 24 concurrent reservations, immutable revisions, conflicting saves, duplication, Decimal pricing, default GST exclusion, direct extraction, mixed-PDF OCR routing, city selection, three DOCX formats, long technical text, image proportions, missing image handling, AI numeric-change rejection and invalid-response handling. Pinned template hashes and PDF persistence with the actual revision database ID are tested.

**Not verified:** live SMTP delivery, live AI calls, production PostgreSQL, deployment, converter output fidelity, or every-page visual rendering. PDF persistence uses a mocked converter fixture in tests; it is not evidence of a valid converted PDF. The runtime did not expose the bundled LibreOffice dependency required by the document skill. The desktop LibreOffice installation was not used for visual QA.

The manual quotation, vendor quotation, two annotated formats and SOP were read locally. Output structure was checked against them, but the generated output is not claimed to faithfully reproduce the manual quotation's visual design. Reference-specific differences in price, Oil & Grease Trap quantity, TN and After UF were documented rather than inferred as universal rules.

Required acceptance work is recorded in `docs/decisions.md`. Do not treat this development build as a production signoff.

## Commercial format follow-up

The full suite now passes 51 tests, including the reference-specific Commercial document structure for both cities, exact Decimal amounts without added GST, malformed/negative/nonfinite amount rejection, customer-block order, subject/price synchronization, selected-term omission, one payment/delivery term, extended-warranty validation, long-term flow, date-based fiscal-year numbering, uniqueness rollback, duplication and canonical saved DOCX reuse.

An isolated Streamlit workflow test exercises negative-price and blank-warranty rejection, unchecked terms, custom-term add/edit/reorder/remove, Save & Preview, and the saved DOCX download. Plant and Equipment/Miscellaneous regression tests remain passing. Python compilation succeeds and the running service on port 8502 responds `ok` to its health endpoint.

Both city demonstration DOCX files were generated privately with explicit fictional-data labels and reviewed as Quick Look thumbnails against the reference. These checks do not establish exact visual fidelity or successful PDF conversion. Quick Look does not reliably reproduce Word table widths, so full converter/PDF QA remains required. See `docs/commercial_quotation.md` for details and configuration.

## Integrated Commercial correction

The main `app.py` once again runs Quotation Master. The updated Commercial editor persists manual fields, text amounts, custom columns and terms through its existing revision/export services. 67 tests pass, including an isolated integrated workflow covering custom reference and amount, save/preview/export, reopen, cached DOCX reuse, city duplication and sidebar history. Plant/Miscellaneous/admin/login smoke checks pass. Both city DOCX thumbnails were inspected after correcting embedded header/footer image crops. Word/PDF every-page rendering remains unverified; Quick Look does not respect all fixed table widths or right-cell alignment. No production records were created for QA.

## Product and numeric amount layout revision

The integrated Commercial form now uses Product Name; changing it never fills Description. New saves require numeric amounts and generate Indian comma grouping, ₹, /-, and Indian amount-in-words. The exact introduction follows Dear Sir and one blank line. Both tables have identical fixed content widths, complete grid borders, middle vertical alignment and actual cell padding. Headers and single-line short terms use exactly 0.77 cm; multiline/amount rows grow from that minimum. Pre-export validation rejects incorrect client/reference/subject/amount/table formatting.

83 tests pass, including the prompt’s four currency examples, invalid numeric inputs, row heights, padding, middle alignment, amount paragraph weights/alignment, same-DOCX live preview conversion and cache, and rejection of damaged amount alignment. Converter/cache tests use a mock and do not certify PDF appearance. City DOCX thumbnails were inspected: logo/footer, introduction, formatted amount/words and row padding are visible without overlap. Quick Look still does not implement all fixed table widths or right-cell alignment; exact PDF rendering remains unverified.
