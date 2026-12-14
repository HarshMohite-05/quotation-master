"""Identify renderer changes so cached previews cannot hide formatting fixes."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Every file whose code changes what a generated quotation looks like.
RENDERER_FILES = (
    'documents/builder.py', 'documents/plant_equipment.py', 'documents/pe_cover.py',
    'documents/pe_formatting.py', 'documents/pe_selected_blocks.py', 'documents/pe_live_html.py',
    'documents/client_ready.py', 'documents/manual_commercial.py', 'documents/manual_miscellaneous.py',
    'documents/tables.py', 'services/consistency.py', 'services/text_formatting.py',
    'services/quotation_polish.py',
)


def renderer_version():
    digest = hashlib.sha256()
    for name in RENDERER_FILES:
        path = ROOT / name
        digest.update(name.encode())
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()


def plant_renderer_version():
    return renderer_version()
