"""Registers city templates, stamps, and assets."""
import sys
from scripts.initialize_database import register_assets

if __name__ == "__main__":
    register_assets()
    print("City assets registration complete.")
    sys.exit(0)
