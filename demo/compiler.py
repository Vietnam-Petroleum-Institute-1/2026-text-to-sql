import calendar
from dataclasses import dataclass, field
from datetime import date

from .catalog import FILTERS, METRICS, NOTE_FACTORIES, SCHEMA, SOURCES, TEXT_LIMIT, quote_ident
from .errors import PlanInvalid, RejectedSQL


FORBIDDEN_SQL = (
    'INSERT', 'UPDATE', 'DELETE', 'DROP', 'ALTER', 'TRUNCATE', 'GRANT', 'REVOKE', 'COPY',
    'CALL', 'MERGE', 'CREATE', 'COMMENT', 'VACUUM', 'LOCK', 'INTO',
)


@dataclass(frozen=True)
class BoundQuery:
    template_id: str
    sql: str
    params: tuple
    limit: int | None = None
    detail: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Compiled:
    queries: tuple
    kind: str
    detail: dict


def assert_select(sql):
    if not isinstance(sql, str):
        raise RejectedSQL('Chỉ chạy SELECT từ template.')
    text = sql.strip()
    upper = ' '.join(text.upper().split())
    if not upper.startswith(('SELECT ', 'WITH ')) or ';' in text or '--' in text or '/*' in text:
        raise RejectedSQL('Chỉ chạy một SELECT từ template.')
    padded = f' {upper} '
    if any(f' {word} ' in padded for word in FORBIDDEN_SQL):
        raise RejectedSQL('Mẫu đọc không được chứa thao tác ghi.')
    return text


def _date_expr(table):
    time_column = SCHEMA[table].get('time')
    if not time_column:
        return None, ''
    column = f't.{quote_ident(time_column["column"])}'
    storage = time_column['storage']
    if storage == 'calendar_key':
        link = time_column['join']
        join = (
            f' JOIN public.{quote_ident(link["table"])} AS d'
            f' ON d.{quote_ident(link["references"])} = {column}'
        )
        return f'd.{quote_ident(time_column["calendar_column"])}', join
    if storage == 'legacy_text':
        return f"pg_catalog.to_date({column}, 'DD/MM/YYYY')", ''
    return column, ''


def compile_records(records):
    table = records['source_key']
    date_expr, joins = _date_expr(table)
    timed = date_expr is not None and table != 'dim_ngay'
    start, end = records['from'], records['to']
    if timed or start or end:
        if date_expr is None or start is None or end is None:
            raise PlanInvalid('Nguồn theo thời gian cần from và to dạng YYYY-MM-DD.')
        if not 0 <= (end - start).days <= 366:
            raise PlanInvalid('Khoảng ngày phải theo thứ tự và tối đa 367 ngày.')
    conditions, params = [], []
    for item in records['filters']:
        column = f't.{quote_ident(item["field"])}'
        if item['value'] is None:
            conditions.append(f'{column} IS NULL')
        else:
            conditions.append(f'{column} = %s')
            params.append(item['value'])
    if start and end:
        conditions += [f'{date_expr} >= %s::date', f'{date_expr} < (%s::date + 1)']
        params += [start, end]
    selected = []
    for col in records['columns']:
        if col == 'NGAY':
            if date_expr is None:
                raise PlanInvalid('Nguồn này không có cột ngày dẫn xuất.')
            selected.append(f'{date_expr}::date AS "NGAY"')
        elif col in TEXT_LIMIT:
            selected.append(f'pg_catalog.left(t.{quote_ident(col)}, 1600) AS {quote_ident(col)}')
        else:
            selected.append(f't.{quote_ident(col)}')
    order = [f'{date_expr} DESC'] if date_expr else []
    keys = SCHEMA[table]['primary_key'] or [col for col in SOURCES[table] if col != 'NGAY']
    order.extend(f't.{quote_ident(col)}' for col in keys)
    sql = f'SELECT {", ".join(selected)} FROM public.{quote_ident(table)} AS t{joins}'
    if conditions:
        sql += ' WHERE ' + ' AND '.join(conditions)
    sql += f' ORDER BY {", ".join(order)} LIMIT %s'
    limit = records['limit']
    query = BoundQuery('records', assert_select(sql), tuple([*params, limit + 1]), limit, {
        'source_key': table, 'columns': list(records['columns']), 'filters': records['filters'],
        'from': start.isoformat() if start else None, 'to': end.isoformat() if end else None,
    })
    return Compiled((query,), 'records', query.detail)


def _periods(year, month):
    items = []
    for kind, period_year, period_month in (
        ('month', year, month),
        ('previous_year_month', year - 1, month),
        ('ytd', year, 1),
        ('previous_year_ytd', year - 1, 1),
    ):
        start = date(period_year, period_month, 1)
        end = date(period_year, month, calendar.monthrange(period_year, month)[1])
        items.append((kind, start, end))
    return items


def compile_metric(metric):
    spec = METRICS[metric['metric_id']]
    periods = _periods(metric['year'], metric['month'])
    active = [item for item in periods if item[1].year >= spec['from_year']]
    queries = []
    if active:
        # Ngoại lệ đơn vị tính NULL của Phú Mỹ chưa được bật.
        values = ', '.join(['(%s::text, %s::date, %s::date)'] * len(active))
        sql = f'''WITH periods(kind, date_from, date_to) AS (VALUES {values}),
units(unit_id) AS (SELECT pg_catalog.unnest(%s::text[]))
SELECT p.kind, u.unit_id,
       pg_catalog.count(f."ID_BAN_GHI") AS rows_found,
       pg_catalog.count(DISTINCT d."NGAY_GIO"::date) FILTER (WHERE f."ID_BAN_GHI" IS NOT NULL) AS days_found,
       pg_catalog.count(DISTINCT d."NGAY_GIO"::date) FILTER (WHERE f."GIA_TRI" > '-Infinity'::float8 AND f."GIA_TRI" < 'Infinity'::float8) AS days_with_value,
       pg_catalog.sum(f."GIA_TRI") FILTER (WHERE f."GIA_TRI" > '-Infinity'::float8 AND f."GIA_TRI" < 'Infinity'::float8) AS tonnes
FROM periods p
CROSS JOIN units u
LEFT JOIN public.dim_ngay d ON d."NGAY_GIO" >= p.date_from AND d."NGAY_GIO" < p.date_to + 1
LEFT JOIN public.fact_san_luong f ON f."ID_NGAY" = d."ID_NGAY" AND f."ID_DON_VI" = u.unit_id
  AND f."ID_SAN_PHAM" = 'SP_URE' AND f."ID_LOAI_SAN_LUONG" = 'LSL_SLSX'
  AND f."ID_KICH_BAN" = 'KB_TT' AND f."ID_NGUON_SAN_PHAM" IS NULL
  AND f."ID_DON_VI_TINH" = 'DVT_TAN'
GROUP BY p.kind, u.unit_id
ORDER BY p.kind, u.unit_id'''
        params = tuple(value for period in active for value in period)
        params = (*params, metric['units'])
        queries.append(BoundQuery('metric_ure', assert_select(sql), params, None, {
            'year': metric['year'], 'month': metric['month'], 'units': list(metric['units']),
        }))
    if metric['include_notes']:
        start = date(metric['year'], metric['month'], 1)
        end = date(metric['year'], metric['month'], calendar.monthrange(metric['year'], metric['month'])[1])
        factories = [NOTE_FACTORIES[unit] for unit in metric['units'] if unit in NOTE_FACTORIES]
        notes_sql = '''SELECT code_id, report_code, report_date, factory,
       pg_catalog.left(note_content, 1600) AS note_content
FROM public.report_notes
WHERE report_date >= %s::date AND report_date < (%s::date + 1)
  AND factory = ANY(%s::text[])
  AND NULLIF(pg_catalog.btrim(note_content), '') IS NOT NULL
ORDER BY report_date DESC, code_id DESC
LIMIT 21'''
        queries.append(BoundQuery('notes', assert_select(notes_sql), (start, end, factories), 20))
    detail = {
        'metric_id': metric['metric_id'],
        'units': list(metric['units']),
        'year': metric['year'],
        'month': metric['month'],
        'periods': [(kind, start, end) for kind, start, end in periods],
        'include_notes': metric['include_notes'],
        'explanation_requested': metric['explanation_requested'],
        'scenario_id': spec['scenario_id'],
        'from': date(metric['year'], metric['month'], 1).isoformat(),
        'to': date(metric['year'], metric['month'], calendar.monthrange(metric['year'], metric['month'])[1]).isoformat(),
    }
    return Compiled(tuple(queries), 'metric', detail)


def compile_plan(plan):
    if plan['action'] == 'records':
        unused = [col for col in plan['records']['filters'] if col['field'] not in FILTERS[plan['records']['source_key']]]
        if unused:
            raise PlanInvalid('Cột lọc nằm ngoài danh mục.')
        return compile_records(plan['records'])
    if plan['action'] == 'metric':
        return compile_metric(plan['metric'])
    raise PlanInvalid('Nhánh này không sinh SQL.')
