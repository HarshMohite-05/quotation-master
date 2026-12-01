"""Apply idempotent, checked-in SQL migrations to the configured private database."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from database.connection import init_schema, transaction
from sqlalchemy import text
init_schema()
for path in sorted((Path(__file__).resolve().parents[1]/'database/migrations').glob('*.sql')):
    sql = '\n'.join(line for line in path.read_text().splitlines() if not line.startswith('--'))
    with transaction() as conn:
        for statement in sql.split(';'):
            if statement.strip(): conn.execute(text(statement))
    print('Applied', path.name)
