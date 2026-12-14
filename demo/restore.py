import re
import secrets
import shutil
import subprocess
from pathlib import Path

from .catalog import SOURCES


IDENT = re.compile(r'^[a-z_][a-z0-9_]{0,62}$')


def _tool(name, configured):
    if configured:
        candidate = Path(configured)
        if candidate.name.lower().startswith(name):
            return str(candidate)
        sibling = candidate.parent / f'{name}.exe'
        if sibling.is_file():
            return str(sibling)
    found = shutil.which(name) or shutil.which(f'{name}.exe')
    if found:
        return found
    for version in ('18', '17', '16'):
        candidate = Path(f'C:/Program Files/PostgreSQL/{version}/bin/{name}.exe')
        if candidate.is_file():
            return str(candidate)
    return None


def _require_ident(value, label):
    if not IDENT.fullmatch(value or ''):
        raise SystemExit(f'{label} chỉ gồm chữ thường, số và dấu gạch dưới.')


def restore_dump(settings):
    dump = Path(settings.dump_path)
    if not settings.dump_path or not dump.is_file():
        raise SystemExit('Cần AI_QUERY_DUMP_PATH trỏ tới file dump còn trên máy.')
    _require_ident(settings.demo_db, 'AI_QUERY_DEMO_DB')
    _require_ident(settings.reader_role, 'AI_QUERY_READER_ROLE')
    try:
        import psycopg
        from psycopg import sql
        from psycopg.conninfo import conninfo_to_dict, make_conninfo
    except ImportError as exc:
        raise SystemExit('Cần cài psycopg để khôi phục dump.') from exc

    password = settings.reader_password or secrets.token_urlsafe(18)
    info = conninfo_to_dict(settings.admin_dsn)
    admin_db = settings.demo_db
    with psycopg.connect(settings.admin_dsn, autocommit=True, connect_timeout=5) as conn:
        exists = conn.execute('SELECT 1 FROM pg_database WHERE datname = %s', (admin_db,)).fetchone()
        if exists:
            raise SystemExit(f'Database {admin_db} đã tồn tại. Hãy chọn AI_QUERY_DEMO_DB khác hoặc xóa database cách ly thủ công.')
        role_exists = conn.execute('SELECT 1 FROM pg_roles WHERE rolname = %s', (settings.reader_role,)).fetchone()
        conn.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(admin_db)))
        if not role_exists:
            conn.execute(sql.SQL('CREATE ROLE {} LOGIN PASSWORD {}').format(
                sql.Identifier(settings.reader_role), sql.Literal(password)))
        else:
            conn.execute(sql.SQL('ALTER ROLE {} LOGIN PASSWORD {}').format(
                sql.Identifier(settings.reader_role), sql.Literal(password)))
        conn.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(
            sql.Identifier(admin_db), sql.Identifier(settings.reader_role)))

    target = make_conninfo(**{**info, 'dbname': admin_db})
    header = dump.read_bytes()[:5]
    if header == b'PGDMP':
        tool = _tool('pg_restore', settings.pg_restore)
        if not tool:
            raise SystemExit('Không tìm thấy pg_restore. Đặt AI_QUERY_PG_RESTORE.')
        subprocess.run([tool, '--no-owner', '--no-privileges', '--exit-on-error', f'--dbname={target}', str(dump)], check=True)
    else:
        tool = _tool('psql', settings.pg_restore)
        if not tool:
            raise SystemExit('Không tìm thấy psql cho dump dạng SQL.')
        subprocess.run([tool, target, '-v', 'ON_ERROR_STOP=1', '-f', str(dump)], check=True)

    with psycopg.connect(target, autocommit=True, connect_timeout=5) as conn:
        conn.execute(sql.SQL('REVOKE ALL ON SCHEMA public FROM PUBLIC'))
        conn.execute(sql.SQL('GRANT USAGE ON SCHEMA public TO {}').format(sql.Identifier(settings.reader_role)))
        conn.execute('REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC')
        for table in SOURCES:
            conn.execute(sql.SQL('GRANT SELECT ON TABLE public.{} TO {}').format(
                sql.Identifier(table), sql.Identifier(settings.reader_role)))
        conn.execute(sql.SQL('ALTER ROLE {} SET default_transaction_read_only = on').format(sql.Identifier(settings.reader_role)))

    host = info.get('host') or '127.0.0.1'
    port = info.get('port') or 5432
    reader_dsn = f"postgresql://{settings.reader_role}:{password}@{host}:{port}/{admin_db}"
    print('Đã khôi phục database cách ly và cấp SELECT cho role reader.')
    print('Gán dòng sau vào .env rồi chạy lại demo. Không commit mật khẩu.')
    print(f'AI_QUERY_SOURCE_DSN={reader_dsn}')
