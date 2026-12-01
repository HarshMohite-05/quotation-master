"""CLI script to verify and index plant image catalog."""
import json
import sys
from pathlib import Path

from config.settings import BASE_DIR
from services.assets import get_plant_images_catalog

if __name__ == "__main__":
    catalog = get_plant_images_catalog()
    print(f"Total plant images in catalog: {len(catalog)}")
    for item in catalog:
        print(f" - {item['name']} ({item['category']}): {item['file_path']}")
    sys.exit(0)
