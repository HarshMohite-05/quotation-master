"""Register a company-approved signatory in private storage; no default identity."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from database.connection import init_schema
from database.repositories import users, assets
from services.permissions import require
from storage.uploads import save_signature_image
p=argparse.ArgumentParser()
p.add_argument('--admin-email',required=True)
p.add_argument('--name',required=True)
p.add_argument('--email',required=True)
p.add_argument('--designation',required=True)
p.add_argument('--image',type=Path,required=True)
a=p.parse_args()
init_schema()
admin=users.get_by_login(a.admin_email)
require(admin,'admin.signatures')
path=save_signature_image(a.name,a.image.name,a.image.read_bytes())
assets.create(asset_type='signature',name=a.name,file_path=path,
              metadata_dict={'designation':a.designation,'email':a.email})
print('Approved signatory asset registered.')
