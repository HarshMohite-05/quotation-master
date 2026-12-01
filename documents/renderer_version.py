"""Identify Plant renderer changes so cached previews cannot hide formatting fixes."""
import hashlib
from pathlib import Path


def plant_renderer_version():
    folder = Path(__file__).resolve().parent
    digest = hashlib.sha256()
    for name in ('builder.py', 'plant_equipment.py', 'pe_cover.py',
                 'pe_formatting.py', 'pe_selected_blocks.py', 'pe_live_html.py', 'client_ready.py'):
        digest.update(name.encode())
        digest.update((folder / name).read_bytes())
    return digest.hexdigest()
