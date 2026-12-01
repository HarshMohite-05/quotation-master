# App presentation and bug review

Changes are limited to the shared app shell, login screen and dashboard presentation. The three quotation formats, their editors, template files and normal document layouts remain unchanged.

- Login: branded header, clear sign-in card, comfortable spacing and responsive adjustments.
- Dashboard: rounded welcome banner, metric cards and buttons.
- Sidebar: readable navigation labels, active-state styling and hover states.
- Dashboard bug: format/office counts now use the same user scope as the main totals. The create shortcut respects create permission.
- Export bug: Plant grid formatting tolerates a missing Table Grid template style and still draws its explicit borders. Normal templates use the existing style and render as before.

Changed application files: `ui/theme.py`, `ui/screens/login.py`, `ui/screens/dashboard.py`, `documents/pe_formatting.py` (missing-style fallback only). Tests: new dashboard scope/permission regression and updated old Plant assertions to match previously requested 16 pt headings and normal table body text.

Validation: full suite 208 passed. Baseline hashes confirmed no changes to quotation format definitions, editors, services, extraction or templates. Only the documented fallback differs in document-generation code. Login and dashboard were visually checked in Chrome; dashboard screenshot uses mocked empty sample data, with no production writes. Main app runs on port 8501.


## Library selection in quotation image controls
At user request, Miscellaneous image blocks and Plant opening-page photos now offer an additional Plant image library source beside existing device uploads. The picker uses actual gallery files, previews the selected image and requires Use this image. Content-addressed attachment copies preserve previously chosen images; WEBP is converted to PNG for Word compatibility. Commercial code and all document layouts remain unchanged. Verified both selectors using isolated UI tests and 46 existing format/export tests.
