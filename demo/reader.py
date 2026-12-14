from .compiler import assert_select
from .errors import DataUnavailable, RejectedSQL


ACCEPTANCE_TONNES = {
    ('DV_PVCFC', 'month'): ('86322.330', 30, 30, 30),
    ('DV_PVCFC', 'previous_year_month'): ('80532.074', 30, 30, 30),
    ('DV_PVCFC', 'ytd'): ('455688.283', 179, 179, 179),
}
FIXTURE_ROW = {
    'NGAY': '2026-06-01',
    'ID_NGAY': 'NG_20260601',
    'ID_BAN_GHI': 'fixture-ure-20260601',
    'ID_DON_VI': 'DV_PVCFC',
    'ID_SAN_PHAM': 'SP_URE',
    'ID_LOAI_SAN_LUONG': 'LSL_SLSX',
    'ID_KICH_BAN': 'KB_TT',
    'ID_DON_VI_TINH': 'DVT_TAN',
    'ID_NGUON_SAN_PHAM': None,
    'GIA_TRI': '2800.500',
}


class FixtureReader:
    mode = 'fixture'

    def __init__(self):
        self.calls = []

    def execute(self, queries):
        checked = tuple(assert_select(query.sql) and query for query in queries)
        self.calls.append(checked)
        return [self._one(query) for query in checked]

    def _one(self, query):
        if query.template_id == 'metric_ure':
            return self._metric(query)
        if query.template_id == 'notes':
            return []
        if query.template_id == 'records':
            return self._records(query)
        raise RejectedSQL('Template không được phép.')

    def _metric(self, query):
        detail = query.detail
        if detail.get('year') != 2026 or detail.get('month') != 6:
            return []
        rows = []
        for unit in detail['units']:
            for kind in ('month', 'previous_year_month', 'ytd', 'previous_year_ytd'):
                sample = ACCEPTANCE_TONNES.get((unit, kind))
                if not sample:
                    continue
                tonnes, rows_found, days_found, days_with_value = sample
                rows.append({
                    'kind': kind,
                    'unit_id': unit,
                    'rows_found': rows_found,
                    'days_found': days_found,
                    'days_with_value': days_with_value,
                    'tonnes': tonnes,
                })
        return rows

    def _records(self, query):
        detail = query.detail
        start, end = detail.get('from'), detail.get('to')
        if start and end and (start > '2026-06-01' or end < '2026-06-01'):
            return []
        for item in detail['filters']:
            if FIXTURE_ROW.get(item['field']) != item['value']:
                return []
        if detail['source_key'] not in ('fact_san_luong', 'dim_san_pham', 'dim_don_vi'):
            return []
        return [{key: FIXTURE_ROW.get(key) for key in detail['columns']}]


def _check_role(connection):
    row = connection.execute('''
        SELECT current_setting('transaction_read_only') = 'on'
           AND current_user = session_user
           AND NOT (rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication OR rolbypassrls)
           AND NOT pg_catalog.has_schema_privilege(current_user, 'public', 'CREATE') AS permitted
        FROM pg_catalog.pg_roles
        WHERE rolname = current_user
    ''').fetchone()
    if not row or not row['permitted']:
        raise DataUnavailable('Role nguồn không phải role chỉ đọc.')


class PostgresReader:
    mode = 'postgres'

    def __init__(self, dsn):
        self.dsn = dsn
        self.calls = []

    def execute(self, queries):
        import psycopg

        checked = [query for query in queries if assert_select(query.sql)]
        self.calls.append(tuple(checked))
        try:
            from psycopg.rows import dict_row
            with psycopg.connect(self.dsn, autocommit=True, connect_timeout=5,
                                 application_name='cnklhd_ai_query_demo', row_factory=dict_row) as conn:
                conn.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
                try:
                    conn.execute("SET LOCAL search_path = pg_catalog")
                    conn.execute("SET LOCAL statement_timeout = '5s'")
                    conn.execute("SET LOCAL lock_timeout = '1s'")
                    _check_role(conn)
                    results = []
                    for query in checked:
                        cursor = conn.execute(query.sql, query.params)
                        results.append([dict(row) for row in cursor.fetchall()])
                    conn.execute('COMMIT')
                    return results
                except DataUnavailable:
                    conn.execute('ROLLBACK')
                    raise
                except Exception as exc:
                    conn.execute('ROLLBACK')
                    raise DataUnavailable('Chưa đọc được nguồn số liệu.') from exc
        except DataUnavailable:
            raise
        except Exception as exc:
            raise DataUnavailable('Chưa kết nối được nguồn số liệu.') from exc


def preflight(dsn):
    reader = PostgresReader(dsn)
    reader.execute([])
