"""Create an allowlisted source copy; never publish or copy private documents."""
import argparse
import shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('destination', type=Path)
args = p.parse_args()
if args.destination.exists(): raise SystemExit('Destination must be new.')
args.destination.mkdir(parents=True)
for directory in ['ai','config','database','documents','extraction','models','quotation_formats','services','storage','ui','scripts','tests','docs','backend']:
    for source in (ROOT/directory).rglob('*'):
        if source.is_file() and source.suffix in {'.py','.yaml','.sql','.md','.txt','.html','.css','.js'} and '__pycache__' not in source.parts:
            target=args.destination/source.relative_to(ROOT)
            target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
for name in ['app.py','streamlit_app.py','legacy_app.py','.dockerignore','.gitignore','README.md','requirements.txt','requirements.lock.txt','packages.txt','Dockerfile']:
    shutil.copy2(ROOT/name,args.destination/name)
# Frontend source is allowlisted explicitly; never copy node_modules or builds.
for name in ['package.json', 'package-lock.json', 'index.html', 'tsconfig.json', 'vite.config.ts']:
    source = ROOT / 'frontend' / name
    target = args.destination / 'frontend' / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
for source in (ROOT / 'frontend' / 'src').rglob('*'):
    if source.is_file() and source.suffix in {'.ts', '.tsx', '.css', '.svg'}:
        target = args.destination / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
for name in ['config.toml','secrets.toml.example']:
    source=ROOT/'.streamlit'/name
    if source.exists():
        target=args.destination/'.streamlit'/name;target.parent.mkdir(exist_ok=True);shutil.copy2(source,target)
# The live employee CSV may contain staff details. Publish blank headers only.
data_dir = args.destination / 'data'
data_dir.mkdir(exist_ok=True)
(data_dir / 'employee_import_template.csv').write_text('employee_id,email,full_name,role,city\n', encoding='utf-8')
(data_dir / 'customer_import_template.csv').write_text('company_name,contact_person,email,phone,address,city,state,pincode,gstin\n', encoding='utf-8')
print('Prepared source only. Review before publishing; no uploads, databases, credentials, templates or seals copied.')
