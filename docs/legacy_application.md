# Nirmaan Quotation Master

Python 3.12 / Streamlit quotation application for Nirmaan WaterTech Solutions Pvt. Ltd.

The existing application has been repaired and extended. This is a development build requiring company asset approval, visual document QA, and deployment integration testing before production use. No repository or company documents have been published or sent to an AI service during development.

## Local launch

```bash
cd /Users/harshmilindmohite/Harsh/nirmaan-quotation-master
source .venv312/bin/activate
python scripts/initialize_database.py
python scripts/migrate.py
streamlit run legacy_app.py
```

Python 3.12.13 and requirements are installed in `.venv312`. For a fresh machine:

```bash
uv python install 3.12
uv venv --python 3.12 .venv312
uv pip install --python .venv312/bin/python -r requirements.lock.txt
```

On first setup, export `INITIAL_ADMIN_EMAIL`, `INITIAL_ADMIN_NAME` and `INITIAL_ADMIN_PASSWORD` through your private environment, then run initialization. There is **no default password**. Initialization does not reset an existing admin's password and does not print passwords. Use a long, unique password. New employee accounts use the recovery screen to set their password through their registered email.

Configuration is read from environment variables or Streamlit secrets. The example `.streamlit/secrets.toml.example` is configuration documentation; it contains no usable credentials. Defaults put SQLite and files outside this repository in `~/.local/share/nirmaan-quotation-master/`. Existing `nirmaan.db`, `storage_data`, and local secrets are preserved; the changed defaults do not automatically migrate that existing data. To reopen existing data, explicitly configure its database and storage paths in your private environment. Back it up and migrate it before use.

## Application behaviour

- Login by email or employee ID, bcrypt password hashes, failed-login lockout, logout and 30-minute inactivity expiry.
- Verified-email recovery uses STARTTLS SMTP, two-hour hashed, single-use tokens. Without SMTP configuration it reports unavailable; it never reveals recovery tokens in the web UI.
- Employees create/edit their own quotations. Admins manage company quotations and administration. Directors view company quotations. Backend quotation reads, writes, duplication, revisions and document exports check access.
- Three formats: Plant and Equipment, Miscellaneous and Commercial. Only Plant and Equipment uses vendor extraction. Commercial omits the technical proposal and agreement sections.
- Saves append immutable revision snapshots and perform an atomic version check. Stale saves leave the database unchanged. Reopen before retrying a conflicting edit.
- Dates use `DD/MM/YYYY`. Number reservations use `NWTS/26_27/005` across both offices. SQLite write locks and PostgreSQL advisory transaction locks serialize reservations. Manual serials use the same unique reservation constraint. Gaps are allowed; reservations are never recycled.
- Decimal pricing. Default GST is zero in calculations, with the selected commercial term stating 18% GST extra. Explicitly choosing a nonzero line GST rate adds tax to the total. Customer quotation count is a separate filename field.
- DOCX, text PDF, scanned/mixed PDF and image reading. OCR renders only pages lacking usable text with PDFium and invokes local Tesseract. Structured candidates and full source text/tables remain available for human review. Vendor prices are excluded from selling-price candidates.
- AI provider adapter uses optional Groq credentials/model. Language suggestions show original and proposed text and require acceptance. Numeric, selected unit and make changes are rejected. This validator cannot prove contractual equivalence; users must review wording. AI outages leave manual workflows available.
- City template/seal and selected image/signature content are copied to private content-addressed storage at save. Revision snapshots record company details and agreement text. Existing historical revisions lacking pinned assets fall back to current configuration.
- Vendor files are copied into customer/FY/project Quotation Inward; generated documents use Quotation Outward, and final PDFs are also copied into Quotation Master.
- DOCX and PDF are persisted. PDF records use the actual revision database ID. Preview PDF downloads are bound to the selected saved revision; old cached PDFs are invalidated. Before conversion, HTML is explicitly a content preview.
- Admin verification records reviewer, revision, status and comments. Generation/download are not blocked by verification status.

## Company setup

Configure `config/cities.yaml` with the approved Mumbai/Ahmedabad Word template and matching seal paths. Existing local files are preserved but their provenance/approval has not been independently verified. Empty company address, tax identity and telephone fields must be filled with approved values; do not infer them. Templates retain headers/footers, section margins, body drawings and nonempty body content. Use a clean approved letterhead, not an annotated quotation with instructions in its body.

Admin screens support template/seal and image-library uploads, employee import and commercial-term editing. Use the Approved Signatories & Agreement admin screen or `scripts/register_signatory.py` to register approved signatories; none is invented by default. Device plant images remain quotation-specific. Keep official assets private unless the company explicitly approves inclusion in a public repository.

`config/commercial_terms.yaml` includes the supplied payment, transport and delivery alternatives. Only selected terms are output. Approved fixed agreement clauses must be placed in `config/agreement_terms.yaml`; it intentionally starts empty. Prior unapproved generic clauses were preserved privately in `~/.local/share/nirmaan-quotation-master/unapproved_agreement_terms.yaml`. Revisions snapshot approved wording rather than asking AI to rewrite it.

## Tests

```bash
python -m pytest -q --disable-warnings
python -m compileall -q ai config database documents extraction models quotation_formats services storage ui scripts
```

The reference-specific Commercial workflow is documented in [commercial_quotation.md](docs/commercial_quotation.md).

See [validation.md](docs/validation.md) for actual results and limitations, [deployment.md](docs/deployment.md) for deployment, and [decisions.md](docs/decisions.md) for reference differences and outstanding work.

## Public source preparation

Do not publish this working directory directly: it already contained private runtime data, local secrets and assets when work began. No `.gitignore` was created or edited; the pre-existing file remains.

```bash
python scripts/prepare_public_source.py /absolute/new/path/nirmaan-public-source
```

This copies an allowlist of code, configuration examples, migrations, tests and documentation, excluding databases, secrets, generated documents, uploads, company assets and virtual environments. Inspect the resulting source before publishing. Build Docker images from this sanitized copy and supply approved assets privately. A public repository does not grant public data access; this application has no unauthenticated document API.
