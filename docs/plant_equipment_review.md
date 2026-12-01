# Plant and Equipment vendor review

The Plant & Equipment workflow retains vendor facts separately from notation proposals and user-approved final values. Commercial and Miscellaneous retain their existing editors and renderers.

## Reference inspection

The AWS and Quotation 173 DOCX references were inspected without modifying either file. The vendor has 22 equipment items (serials 15 and 17 are absent), 15 client-scope rows and eight water parameters with a separate After UF stage. Quotation 173 provides presentation guidance, not universal project defaults.

The Plant renderer uses the inspected A4 dimensions, 1.95439 cm top / 2.2225 cm bottom / 2.54 cm side margins, Times New Roman 12 pt body, blue 14 pt bold/underlined headings (`1A6CA8`), gray table headers (`BFBFBF`) and reference table proportions. It retains the selected city's frozen letterhead and seal. The introduction and optional image occupy the opening page; technical content and pricing start on separate pages. No page count is fixed.

## Editing and review

1. Upload and extract the vendor PDF or DOCX. The retained source has a SHA-256 checksum. DOCX references use actual paragraph or table/row locators; reliable PDF table pages are retained. OCR-only material requires manual verification.
2. Populate the existing editor. Equipment and client rows have stable unique IDs, separate original/display serials and editable verbatim quantities. Water rows and treatment-stage columns have stable IDs.
3. Edit technical data, scope, prices, terms, user content and images. Saving does not require a complete quotation. Reopening restores the saved revision, including unresolved review records.
4. In **Review & Validate**, compare original, proposal and final values. Accepting a language proposal does not approve it. Overrides and exclusions need reasons. Unchanged vendor values can be approved together; uncertainties and mandatory decisions remain pending.
5. Decide TN, UF outlet stage/qualifications, STP/ETP ambiguity, uncertain coating/manufacturer wording, supplier limitations, commercial overrides, warranty consistency and optional warranty conditions as applicable. Related edits invalidate previous decisions.
6. Preview the saved draft. The actual DOCX renderer feeds PDF conversion and page images. DOCX/PDF exports require final approvals, validation and existing permissions. PDF failure leaves a labeled content-only fallback and an editable draft.

Vendor price is private. Neither the ₹14,35,000 reference cost nor its difference from ₹15,93,000 supplies an automatic markup. Internal costing offers explicit markup-on-cost or margin-on-selling-price suggestions; the user enters the approved selling price independently or explicitly approves and applies a calculation to a quantity-one selling line. Optional offers remain separate text and are never added automatically.

## Data and versions

`plant_review` in the existing revision JSON retains immutable original extraction, source locators, normalization proposals, final values, status, origins, decisions and field audit histories. Equipment/client IDs, water-grid IDs, custom content, images, internal costing and prices persist in the same snapshot. No new quotation numbering or revision system is introduced. Existing historical exports keep their original renderer; edited/saved Plant drafts use the new reviewed renderer.

No approved Equipment Master/alias library was found, so vendor equipment names are retained rather than matched to an invented database. The global agreement master remains unchanged. Plant defaults supply the ten Nirmaan agreement clauses checked against the supplied Quotation (016) PDF; they remain selectable and editable, with custom clauses supported. Quotation 173's extended warranty, prices, customer details and corrected TN range are not installed as defaults.

## Validation and practical limits

Deterministic parsing recognizes equipment, civil scope, design, water and price tables and captures source text/notes. Unusual layouts and scanned documents can still require manual mapping; users must verify source coverage rather than infer extraction completeness from confidence. No unverified AI result changes draft facts. AI authentication, transient service failures and malformed results preserve manual review.

Automated checks use synthetic data and isolated databases. Layout QA uses a synthetic copy of the source technical content. Final project approval must be performed by the user; the reference discrepancies are deliberately unresolved in newly extracted drafts.

## Changed files

New modules: `extraction/plant_records.py`, `services/plant_review.py`, `ai/plant_review.py`, `documents/plant_equipment.py`, `ui/components/plant_review.py`, `ui/screens/plant_preview.py`.

Extended integration: `extraction/docx_reader.py`, `extraction/pipeline.py`, `extraction/field_mapper.py`, `ai/quotation_analysis.py`, `services/quotations.py`, `services/review.py`, `services/validation.py`, `documents/builder.py`, `documents/context.py`, `documents/docx_export.py`, `ui/editors/plant_equipment.py`, `ui/screens/extraction_review.py`, `ui/screens/quotation_editor.py`, `ui/screens/preview_download.py`, `ui/components/technical_form.py`, `ui/components/review_checklist.py`.

Verification: `tests/test_plant_review.py`, `tests/plant_equipment_ui_smoke.py`, `tests/plant_extraction_ui_smoke.py`. This document records the workflow, reference inspection and limitations.

## Editor bug fixes — 9 October 2026

Pricing widgets now follow stable line IDs, so deleting a line preserves other lines and their unsaved amounts. The editor retains quantities and exposes quantity, discount and GST controls. DOCX line amounts use unit rate, quantity and discount once; amounts retain paise and negative signs. GST and other financial adjustments appear in a totals breakdown. Non-finite numeric inputs no longer crash draft calculations.

Commercial preset selections update the details field while subsequent custom edits remain editable. Accepted scope language suggestions now apply to the editor. Review decisions clear the corresponding term and note widget state. Disabling the opening image preserves its selection for re-enabling. Final DOCX generation stops if saving fails due to a version conflict.

Exact document previews render on Refresh Preview instead of on every field edit. The cached preview indicates when the draft has changed, and switching quotation/revision clears the cache. Regression checks cover pricing deletion, quotation isolation, presets/custom edits, accepted language, quantities/discounts and document amount/tax output.

Draft DOCX downloads are available directly in the Plant editor and saved preview, including when review is pending or PDF conversion is unavailable. They use the same renderer as final documents, carry a Draft filename, and retain quotation download permissions. Final generation opens the saved preview with a persistent download control. An empty signatory registry no longer displays an admin configuration message.


## Correction review — source separation and existing drafts

### Root causes

Extraction populated customer terms directly from vendor agreement/condition paragraphs. A heading changed to “Vendor agreement — review” did not make its legal content suitable for the customer. Existing contaminated snapshots persisted across code updates. Transportation allowed both alternatives in a single value, site could print empty, and zero pricing depended on review metadata. Standalone page-break paragraphs could create an extra empty page when technical content already ended at a page boundary. Cropped letterhead images relied on reader-specific OOXML crop handling.

### New drafts and output

Vendor conditions and agreements now remain in `vendor_reference`, also preserved in immutable original extraction and internal review. Customer agreement terms start with the ten Nirmaan clauses. No vendor pricing, automatic markup, Aquawholly closing or known vendor-review legal entries are rendered as Nirmaan terms. Transportation requires one explicit selection; site needs a value or an explicit Omit Site selection. Final Plant generation validates both new and legacy snapshots and rejects zero rates and placeholder descriptions. Draft DOCX remains downloadable while review is pending, without a registered signatory.

Technical section selections and exclusion reasons persist. Approved section exclusions remove corresponding content approval targets while retaining source-coverage decisions. All 22 extracted equipment entries and 15 civil rows were accounted for in the sample-based QA copy; original source serials remain traceable even when display numbering is sequential.

Engineering notation uses supported superscripts, preserving identifiers and quantities such as `1W + 1S`. Conservative spelling suggestions remain reviewable; TN “90 to 10”, UF qualifications and “MS Power Coating” are retained as source facts requiring decisions. Water-stage labels use targeted customer wording without globally replacing equipment manufacturers or model names.

The first-page introduction and opening image behavior are retained. Technical and commercial sections begin with paragraph page boundaries rather than separate empty break paragraphs. Tables repeat headers, prevent normal row splitting and use 0.77 cm minimum row heights that expand with content. Agreement headings are black/bold with 12 pt prose; clause paragraphs stay together. Generated copies materialize header/footer picture crops; original templates remain unchanged. Page count follows content.

### Repair an affected draft

Open the latest Draft and expand **Repair vendor-imported terms**. Inspect the listed entries, record a repair reason and click **Apply repair to editable draft**. Review the result, then **Save Quotation Draft**. Apply does not write the database; Save creates the normal next revision. Repair archives only known imported review entries internally, restores missing standard clauses and retains genuine custom clauses and existing edits to Nirmaan clauses. Edited imported entries are also retained as unselected custom clauses for review. The repair records actor, reason and timestamp and is idempotent. Generated/approved quotations require an editable draft revision first. Historical snapshots and generated documents remain intact.

### Changed files for this correction

- Source/default content: `ui/screens/extraction_review.py`, `quotation_formats/plant_equipment_defaults.py`, `extraction/plant_records.py`.
- Review, repair and validation: new `services/plant_content.py`; `services/plant_review.py`, `services/validation.py`, `services/text_formatting.py`.
- Editor: `ui/editors/plant_equipment.py`, `ui/components/plant_review.py`.
- Rendering/export: `documents/plant_equipment.py`, `documents/docx_export.py`.
- Regression checks: new `tests/test_plant_content.py`; `tests/test_plant_review.py`, `tests/test_plant_equipment_format.py`, `tests/plant_equipment_ui_smoke.py`, `tests/plant_extraction_ui_smoke.py`.

### Verification and limitations

Automated checks use isolated databases and storage. **Result: 166 tests passed** (193 existing deprecation warnings). Both Plant editor and extraction smoke scripts passed. The complete regression suite covers Commercial, Miscellaneous, authentication, numbering and revisions alongside Plant. Editor smoke checks cover draft download availability, pricing deletion and quantities, presets/custom edits, preview caching, save/reopen and repair with the original saved revision preserved. Extraction smoke checks confirm vendor references remain internal and ten Nirmaan clauses populate customer agreements.

A synthetic quotation using the AWS technical content was rendered from DOCX to PDF and all nine page images inspected. It contains 22 equipment and 15 civil rows, readable expanded rows, repeated table headings, preserved first-page introduction, a separate commercial start, ten agreement clauses and the Nirmaan closing/seal. No blank page, clipped row or imported vendor legal heading/closing appeared. Its selling price and customer details are synthetic; it is not a customer-approved quotation. Production quotations, sample files and historical generated files were not changed during this correction's testing.

Project-specific TN, UF, plant-type, coating/manufacturer, supplier limits, warranty differences and source coverage still require explicit decisions. Final export can remain blocked by those real unresolved decisions; draft download is available. Scanned or unusual source layouts still require manual verification. DOCX/PDF layout can vary across Word and LibreOffice; visual QA here used the bundled LibreOffice renderer.

## Opening-page-only implementation — 9 October 2026

Inspected `5.Quotation Format - Copy.docx` and applied its first-page instructions. The manual field is **Plant / Equipment Name**; existing prefix normalization and fixed introduction use that value. Reference/date retain the numbering service and right tab. Opening customer text has explicit left alignment and zero first-line/right indents, required 12 pt typography and existing emphasis; subject remains 14 pt blue/bold/underlined. Existing Site/attention and salutation spacing are preserved.

Add Image defaults to No. Yes opens PNG/JPEG upload, retaining catalog support and saved selections. Images are centered and scaled proportionally against a conservative remaining-page text budget, instead of a fixed 9.5 cm height. Captions are suppressed. Replacement uses the existing uploader; removal clears the selection. Excessive opening content raises a clear fit validation message without reducing font sizes. The budget reserves letterhead and line-box tolerance; unusual font substitution can still differ between Word and LibreOffice.

Only `documents/plant_equipment.py` opening-page code, the manual field label in `ui/editors/plant_equipment.py`, and first-page image controls in `ui/components/plant_review.py` changed. No subsequent-page renderer, extraction, pricing, terms, other format, numbering or permission behavior changed. Added first-page overflow/aspect/caption tests and image save/reopen/removal smoke checks.

Verification: **168 tests passed**. Visually inspected the opening page with no image and a tall synthetic uploaded image. Both remained nine-page documents. All eight subsequent page PNGs were pixel-identical to the pre-change render, and adding the image also left those eight pages pixel-identical. Testing used synthetic data and isolated storage/databases; supplied references and production quotation data remained untouched.

## Same-screen editing and preview — 9 October 2026

The Plant editor now places its editing tabs beside a scrollable preview of the actual DOCX-converted PDF pages. Automatic refresh defaults to enabled and runs after submitted edits change the draft fingerprint; unchanged drafts reuse the cached render. Users can disable automatic updates and refresh manually. Rendering errors retain editing and draft download; PDF conversion failures display a clearly labeled approximate content preview.

Technical section selection is expanded by default and labeled for content from page 2 onwards. A vendor-source expander explains which tab controls each content type and exposes immutable extraction plus a permission-checked download of the retained vendor file. Existing row removal/reordering and section-exclusion reasons remain in effect. Opening and closing renderers, extraction rules, default terms and historical saved quotations are unchanged. This remains structured extraction into Nirmaan formatting, not lossless vendor-page embedding; unusual layouts still require source comparison and manual additions.

## New template upgrade — Page 1 review stage

Implemented Page 1 from the approved upgrade request. New Plant editor drafts use a manually typed quotation suffix, date-derived Indian financial year, explicit client/address/site/attention inputs, editable greeting and passage, standard-passage updates until edited, reset, and optional device photo. The template uses its original 9 pt reference and 14 pt blue/bold/underlined subject. The copied template removes instruction notes in favour of tags; cover output fills slots and removes unused photo space. Photo dimensions preserve aspect ratio within 4.5 × 3.2 inches.

Proofreading uses the existing configured AI client with a Plant-only prompt. Suggestions display an escaped word diff; Accept changes is required. Failures, malformed JSON, changed numeric facts and changed paragraph counts preserve the original passage. Mocked checks verify the acceptance flow; live provider quality is not claimed.

Plant-only saving updates the existing register reference and appends the normal revision, while retaining a complete latest input record in additive `pe_quotations` storage in the same transaction. No existing table definition, shared service, numbering helper or export helper was modified. The existing upload still creates an internal initial register reservation; the visible document reference comes from the manual field and is applied to the register on Save. Blank manual numbers remain saveable as incomplete drafts and block final output. Duplicate/reserved numbers are rejected with rollback. Plant-only export wrappers add cover validation before calling existing exporters. Unedited historical snapshots retain the previous renderer; opening/saving in the updated editor upgrades the cover.

Scope of this checkpoint: Page 1 only. Rich vendor mapping, Page 3 pricing changes, Page 4 terms/signature changes, custom-term persistence, new filename rules and final end-to-end acceptance are deferred until the user's Page 1 review. The technical/price/closing renderer remains the existing implementation.

Verification: 77 targeted tests passed, including existing Commercial and Miscellaneous document tests. Plant editor smoke checks passed for save/reopen, preview updates/caching/navigation, rows/prices, vendor-term repair and photos. Before/after Commercial and Miscellaneous examples each had all 21 DOCX package parts byte-identical; ZIP archive timestamps are not treated as content changes. The cleaned template changes only `word/document.xml`; headers, footers, styles, media, numbering and their relationships are preserved. A one-page Kothari cover sample was rendered and visually inspected. The packaged renderer produced PDF but PNG rasterisation required the project's existing PDFium library because Poppler is unavailable; no dependencies were installed or upgraded.

Modified: `documents/plant_equipment.py`, `ui/editors/plant_equipment.py`, `ui/screens/plant_preview.py`, this document.
Created: `ai/pe_proofreading.py`, `database/pe_tables.py`, `documents/pe_cover.py`, `documents/pe_export.py`, `services/pe_cover.py`, `services/pe_quotations.py`, `services/pe_validation.py`, `ui/components/pe_cover.py`, `tests/test_pe_cover.py`, `templates/plant_equipment/quotation_format.docx`.

## Generic vendor preview — Stage 1, revised prompt

Implemented the approved first stage (upload and original vendor preview). Plant uploads now use a separate source-block pipeline instead of AI extraction into fixed equipment fields. DOCX extraction reads complete paragraphs, runs, headings, list metadata, tables with merged-cell geometry, embedded images and text boxes in source order. Text PDFs use positional text/table extraction; scanned pages and image uploads use OCR. Original upload bytes are retained and downloadable. Word page images come from LibreOffice conversion of the original upload; Word-versus-LibreOffice pagination can differ. No source text is rewritten or summarised.

The preview shows original page images beside a searchable complete block inspector, with clickable outlines and manual lock overrides. Generic detection marks vendor identity/reference, customer addressing, commercial/legal content, pricing and signature content as locked. Locks are reversible. Ambiguous Word-to-PDF outlines are advisory; unmapped blocks remain in the inspector. OCR blocks require source verification; ruled tables can be recovered, but unruled or complex merged scanned tables may require manual reconstruction in a later editing stage.

Page 1 navigation retains the source document and manual overrides in the draft. Returning from the preview to Page 1 preserves unsaved fields and the existing quotation ID. Continuing a new source creates an empty technical selection rather than auto-inserting vendor-derived equipment. Picking/editing, undo/redo, selected-block export, pricing, agreements and final-download acceptance remain future stages under the prompt's staged-review requirement. The existing technical editor remains available but does not yet consume arbitrary picked blocks.

Verification: 77 targeted tests passed. Isolated Streamlit smoke checks passed for block selection, unlock persistence, back/upload/resume and Page 1 roundtrip without losing unsaved inputs or creating duplicate quotations. Full-pipeline examples: STP (102 blocks, 10 pages), RO (103 blocks, 9 pages), a third vendor DOCX with merged cells, a text PDF, and a scanned PDF. The text PDF avoids OCR. The scanned table and note were retained; OCR read COD as CoD, demonstrating the verification requirement. Commercial/Miscellaneous code, shared extraction/export/numbering helpers and database definitions were unchanged in this stage. See `output/pe_vendor_stage1/regression_report.json`.

Running review demo: `http://localhost:8502/`; main app: `http://localhost:8501/`. The demo uses retained example files and does not create quotations.

Modified: `ui/screens/vendor_upload.py`, `ui/screens/extraction_review.py`, `ui/editors/plant_equipment.py`, this review document.
Created: `extraction/pe_pipeline.py`, `extraction/pe_docx_blocks.py`, `extraction/pe_pdf_blocks.py`, `services/pe_vendor_blocks.py`, `documents/pe_vendor_preview.py`, `ui/components/pe_steps.py`, `ui/components/pe_vendor_preview.py`, `ui/components/pe_vendor_page/index.html`, `tests/test_pe_vendor_blocks.py`, `tests/pe_vendor_preview_ui_smoke.py`. Review samples and demo are in `output/pe_vendor_stage1/`.

## Vendor preview access and selection fix — 10 October 2026

Existing Plant drafts created by the legacy upload flow now expose **Open vendor quotation preview & select content** whenever their retained source exists. Opening this reads the retained original into the generic source-block representation without creating a second quotation or saving over the draft. The original preview defaults to native Streamlit page images, so viewing the document does not depend on the optional custom outline component.

The inspector now supports adding an individual unlocked block or an entire heading section (locked descendants are excluded), with duplicate prevention and a selected-block count. Selected paragraphs can be edited; blocks can be removed and reordered. Returning to Page 1 copies selections into the existing draft. The Plant renderer replaces only the technical middle with the explicit selection, preserving complete paragraph runs, table text and merged cells. Legacy drafts keep their previous technical renderer until the user selects source blocks. Removing all selected blocks keeps an intentionally empty technical middle.

Verification: 77 targeted tests passed, including three selection/export tests checking section selection, lock exclusion, source immutability, complete notes, formatting, merged tables, omission of unselected legacy content and retention of cover/pricing. Isolated UI smoke checks passed for section selection, unlock persistence and same-quotation roundtrip. In the live browser, the user's existing retained 10 KLD MBR vendor file opened with all 12 original pages and 94 source blocks. The app remains running on port 8501.

This fixes visible source access and basic picking. Cell editing and row/column subsets, undo/redo, cleanup tools and the remaining price/agreement workflow from the broader staged prompt are still pending.

## Reference-video picking and editing — 10 October 2026

Reviewed the user's 78-second `NWTS_PE_pick_from_vendor_flow.mp4`. The essential interaction is original vendor pages on the left with hover **+ Add**, and the customer quotation updating on the right. Replaced the editor's separate inspector navigation with a Plant-only picking workspace. It scrolls through all original pages, adds source blocks directly, retains a fallback section inspector/manual unlock, and shows the current unsaved quotation alongside it. The custom page component now registers its render handler before component-ready, keeps a fixed scroll viewport, preserves source scroll position and provides a distinct add event. It avoids repeated image rebuilding when its arguments have not changed.

An Edit picked content screen provides individual cell/text editing, remove/reorder, row/column projection with merged-cell preservation, and undo/redo for workspace changes. Cleanup is explicit and reversible (vendor-name replacement, m3 → m³, Pabbles → Pebbles, and context-limited Send → Sand); numeric values stay unchanged and reversed ranges are flagged. Source records remain unchanged by picked-content edits. Instant preview is escaped HTML derived from the generated DOCX. Exact PDF preview is optional and uses the same DOCX bytes; instant HTML is not a claim of exact pagination. Existing pricing and agreement editors remain reachable through Page 1 & other pages. The remaining wizard redesign for those later stages is not completed at this checkpoint.

Verification: 81 targeted tests passed before the final cover-lock refinement; isolated UI navigation checks passed, including entry to the pick/edit workspace and preservation of unsaved Page 1 fields. Real browser checks in the save-disabled review demo passed: hover/direct Add of a heading and water table, editing TN to 90 to 100 ppm, removing After UF column, live preview cell count confirmation, undo restoration and redo removal. The main app was refreshed without restarting or clearing its session and verified on the new two-panel workspace with the user's existing three selected blocks retained. App startup file bytes remain unchanged.

Modified this checkpoint: `ui/editors/plant_equipment.py`, `ui/components/pe_vendor_page/index.html`, `services/pe_vendor_selection.py`, `services/pe_vendor_blocks.py`, selection/UI tests and this document. Created: `ui/components/pe_pick_workspace.py`, `documents/pe_live_html.py`, `services/pe_picked_cleanup.py`, plus the local review demo `output/pe_video_reference/demo.py`. Main app: `http://localhost:8501/`; reference-flow demo with saves disabled: `http://localhost:8503/`.


## Completed reference-video flow (10 October 2026)

The Plant & Equipment workspace now connects Page 1, original vendor picking, selected-content editing, price/commercial terms, agreements/signature, and downloads. Picked paragraphs and tables replace only the technical middle; the template cover and own closing pages retain their renderers. Source files remain unchanged. Table row/column selection, individual cell edits, reordering, removal, original restoration, and undo/redo are available. Deterministic cleanup has an audit log; suspicious numerical ranges require manual correction.

Instant HTML preview responds to changes; exact PDF preview verifies final pagination. Selected exports require review of the current selection and preserve revision-specific DOCX/PDF files. Legacy and other quotation formats retain their existing validation and export routes.

Validation: 83 targeted tests passed. The isolated UI flow exercised cover editing, selecting, saving without duplicate quotations, pricing, terms, signature, review, and DOCX/PDF generation. Rendered export pages were visually inspected. Browser verification confirmed direct picking and editing a water table from four to three columns and correcting TN to 90–100 ppm, with undo/redo. App runs on port 8501; a save-disabled reference example runs on 8503.


### Updated standard cover passage
The standard passage now uses the user-provided two paragraphs beginning “We sincerely thank you…”. It inserts the manually entered subject in bold, with volume units formatted, and does not insert the site into the passage. Custom or accepted proofreading text remains untouched. The broader reference-video layout revision remains in progress.


### Plant document formatting standards
Body and table text now use Times New Roman 12 pt, left alignment and single spacing. Subjects use blue/bold/underlined 14 pt centred; section headings use 16 pt and subheadings 14 pt, blue/bold/underlined and left aligned. Grid table headers are bold/centred and numeric cells centred, with fixed column widths. Numeric serials have at least three digits (5 → NWTS/FY/005); both cover and price reference use the same Plant reference. Export filenames use the padded reference. Excel allocation and WhatsApp announcement remain manual, with a reminder beside the serial input. No messages are sent automatically.


### Closing-page continuation and table refinement
The price greeting and introductory line stay with the price heading/table. Header rows use White, Background 1, Darker 25% (BFBFBF fallback), bold centred text, and all rows have a 0.77 cm minimum with room for multiline content. Headerless tables retain normal first data rows without shading or bold; empty header rows are no longer generated. Text is left aligned, amounts/quantities centred, and cell content vertically centred. Ordinary selected body paragraphs no longer inherit vendor bold.


### Consistent columns, note labels and page flow
Plant table alignment is now decided per column, including text values in quantity/amount columns. Cells use 100 dxa horizontal padding rather than inserted spaces. Note labels alone are black, bold and underlined; their wording remains ordinary 12 pt text. Paragraphs keep their lines together, headings stay with their content, rows cannot split between pages, and paragraphs within a row remain together. A point larger than a full usable page must still flow across pages.


### Editable blocks and drag ordering
The Edit screen now offers per-block Bold/Italic/Underline, paragraph/section/subheading/bullet/numbered presentation, and left/centre/right alignment. Users can insert new paragraphs, lists, headings and grid tables before any block or at the end, with editable table dimensions at creation. A Plant-only local drag component reorders whole blocks and validates the ID sequence. Undo/redo includes insertions, formatting and ordering. Explicit user formatting prints, while default body paragraphs remain normal weight and Note labels retain their prescribed style.


### Editor bug fixes
Cell/text commits trigger a fresh render so range warnings clear immediately. Numbered/bullet conversions strip existing markers and skip blank lines. Invalid/stale drag orders are validated before recording history. Regression verification: 72 document/format tests, one dedicated editor UI test, and the full isolated upload/edit/save/export flow passed.


### Retain position when formatting
The Edit screen uses a keyed 680px scroll panel with autoscroll disabled and stable keyed block expanders. Add/reorder panels start collapsed. Browser verification changed points 8 and 9 to bullets: point 8 retained scrollTop 3828 before/after; point 9 stayed at 4367 after its change. Twelve editor/render regression tests passed.


### Final AI spelling and grammar review
The Download screen offers a complete quotation check across the cover, picked paragraphs/table cells (including nested tables), pricing descriptions and selected terms. AI returns proposals only; each correction is shown with a word diff and checkbox. Explicit Accept selected corrections applies only chosen suggestions, while Keep my quotation leaves it unchanged. Numeric/unit/line-structure changes are rejected; changed drafts invalidate proposals. API unavailability or invalid results leave all content untouched. This uses the existing configured AI client.


### AI review validation fix
Reviews now use smaller text-budgeted batches. A rejected numeric/unit/line-break suggestion is reported individually without discarding safe suggestions from other passages. JSON field IDs may be strings or integers; fenced JSON is accepted. Provider failures are shown with their actual user-facing reason, and incomplete checks are never labelled as error-free. Live configured AI verification returned one suggestion on synthetic text without changing the draft. Four dedicated regression cases verify acceptance, protected values, isolated rejection and visible provider failure.


### Provider JSON-mode and rate-limit handling
Plant report requests retry once without forced JSON mode when the provider reports JSON validation rejection (400); the same local content safeguards still apply. Requests use smaller batches/output budgets, and a rate-limit response stops further requests and clearly labels the incomplete review. No shared AI client or other quotation format was changed. A fallback regression test verifies acceptance remains mandatory.
