"""Read a PostgreSQL archive as text. No database connection is made."""

import argparse
from collections import Counter
from datetime import date, datetime, time
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

from catalog_metadata import COLS, DATE_COLUMNS, OVERRIDES, RELATIONS, VIEW_COLUMNS


IDENT = r'"(?:[^"]|"")*"|[a-z_][a-z_0-9]*'
SOURCE = r'(?:dim_\w+|fact_\w+|report\w*|bao_cao_san_luong_ton_kho|qtks_plan_indicator|qtks_monthly_plan)'
RELATION = re.compile(r'^CREATE (TABLE|VIEW) public\.(\w+)', re.M)
COPY = re.compile(r'^COPY public\.(\w+) \(([^\n]+)\) FROM stdin;\n(.*?)^\\\.$', re.M | re.S)
ESCAPE = re.compile(rb'\\([0-7]{1,3}|x[0-9a-fA-F]{1,2}|.)', re.S)
FOREIGN_KEY = re.compile(rf'FOREIGN KEY \(({IDENT})\) REFERENCES public\.(\w+)\(({IDENT})\)')
PRIMARY_KEY = re.compile(r'PRIMARY KEY \(([^)]+)\)')


def unquote(name):
    return name.removeprefix('"').removesuffix('"').replace('""', '"')


def decode(value):
    if value == r'\N':
        return None
    # PostgreSQL COPY emits UTF-8 text and backslash escapes. Decode byte escapes
    # together so adjacent escapes can represent one multibyte character.
    def replace(match):
        char = match[1]
        if char[:1] in b'01234567':
            return bytes([int(char, 8)])
        if len(char) > 1 and char.startswith(b'x'):
            return bytes([int(char[1:], 16)])
        return {b'b': b'\b', b'f': b'\f', b'n': b'\n', b'r': b'\r', b't': b'\t', b'v': b'\v'}.get(char, char)

    return ESCAPE.sub(replace, value.encode()).decode()


def read_archive(pg_restore, archive):
    def run(*args):
        return subprocess.run([pg_restore, *args, str(archive)], check=True, stdout=subprocess.PIPE).stdout.decode('utf-8-sig').replace('\r\n', '\n')

    ddl = run('--schema-only', '--no-owner', '--no-privileges', '-f', '-')
    toc = run('-l')
    entries = [line for line in toc.splitlines() if re.search(rf' TABLE DATA public {SOURCE} ', line)]
    with tempfile.TemporaryDirectory() as folder:
        selected = Path(folder) / 'tables.list'
        selected.write_text('\n'.join(entries) + '\n', encoding='utf-8')
        data = run('--data-only', '-L', str(selected), '-f', '-')
    return ddl, data, len(entries)


def describe(ddl):
    tables = {}
    for match in RELATION.finditer(ddl):
        kind, name = match.groups()
        block = ddl[match.start():ddl.index('\n\n', match.start())].rstrip()
        columns = []
        declarations = dict(VIEW_COLUMNS.get(name, {}))
        if kind == 'TABLE':
            for line in block.splitlines()[1:]:
                field = re.match(rf'^    ({IDENT}) (.+?)(?:,)?$', line)
                if field:
                    identifier, declaration = field.groups()
                    declarations[unquote(identifier)] = declaration
        for column, declaration in declarations.items():
            description = OVERRIDES.get((name, column), COLS.get(column))
            if not description:
                raise ValueError(f'Missing column description: {name}.{column}')
            columns.append({'name': column, 'type': re.split(r' DEFAULT | NOT NULL$', declaration, maxsplit=1)[0],
                            'nullable': 'NOT NULL' not in declaration if kind == 'TABLE' else None,
                            'declaration': declaration, 'description': description})
        tables[name] = {'kind': kind.lower(), 'description': RELATIONS[name], 'columns': columns,
                        'definition': block, 'constraints': [], 'indexes': [], 'primary_key': [], 'foreign_keys': []}
    for table, constraint in re.findall(r'^ALTER TABLE ONLY public\.(\w+)\n    ADD CONSTRAINT ([^;]+);', ddl, re.M):
        relation = tables[table]
        relation['constraints'].append(constraint)
        primary = PRIMARY_KEY.search(constraint)
        if primary:
            relation['primary_key'] = [unquote(column) for column in primary[1].split(', ')]
        foreign = FOREIGN_KEY.search(constraint)
        if foreign:
            column, target, target_column = foreign.groups()
            relation['foreign_keys'].append({'column': unquote(column), 'table': target, 'references': unquote(target_column)})
    for index, table in re.findall(r'^(CREATE (?:UNIQUE )?INDEX \w+ ON public\.(\w+) [^;]+;)', ddl, re.M):
        tables[table]['indexes'].append(index)
    for table, column, default in re.findall(rf'^ALTER TABLE ONLY public\.(\w+) ALTER COLUMN ({IDENT}) SET DEFAULT ([^;]+);', ddl, re.M):
        next(field for field in tables[table]['columns'] if field['name'] == unquote(column))['default'] = default
    for name, relation in tables.items():
        column = DATE_COLUMNS.get(name)
        if name.startswith('fact_'):
            date_fk, = [fk for fk in relation['foreign_keys'] if fk['column'] == 'ID_NGAY' and fk['table'] == 'dim_ngay']
            relation['time'] = {'column': 'ID_NGAY', 'storage': 'calendar_key', 'join': date_fk, 'calendar_column': DATE_COLUMNS['dim_ngay']}
        elif column:
            storage = 'timestamp' if name == 'dim_ngay' else 'legacy_text' if column == 'ngay' else 'date'
            relation['time'] = {'column': column, 'storage': storage}
        if name in ('dim_ngay', 'bao_cao_san_luong_ton_kho') or name.startswith('fact_'):
            relation['derived_columns'] = [{'name': 'NGAY', 'type': 'date', 'description': 'Ngày lọc theo lịch, API xuất dạng YYYY-MM-DD.'}]
    return tables


def parse_date(raw, storage):
    date_format = '%d/%m/%Y' if storage == 'legacy_text' else '%Y-%m-%d'
    if storage == 'timestamp':
        parsed = datetime.fromisoformat(raw)
        if parsed.tzinfo or not re.fullmatch(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:\.\d{1,6})?', raw):
            raise ValueError(raw)
        return parsed
    parsed = datetime.strptime(raw, date_format).date()
    if parsed.strftime(date_format) != raw:
        raise ValueError(raw)
    return parsed


def profile(data, schema, expected):
    dimensions, stats, calendar = {}, {}, {}
    blocks = sorted(COPY.findall(data), key=lambda block: block[0] != 'dim_ngay')
    if len(blocks) != expected:
        raise ValueError(f'Expected {expected} COPY blocks, read {len(blocks)}')
    for name, header, body in blocks:
        columns = [unquote(column) for column in header.split(', ')]
        if columns != [field['name'] for field in schema[name]['columns']]:
            raise ValueError(f'COPY columns do not match DDL for {name}')
        fields = [col for col in columns if not col.startswith('KHOA_')] if name.startswith('dim_') and name != 'dim_ngay' else []
        contract = schema[name].get('time')
        observed = {field: Counter() for field in fields}
        nulls = Counter()
        dates = set()
        invalid = Counter()
        lookup = []
        size = 0
        for line in body.split('\n')[:-1]:
            values = [decode(part) for part in line.split('\t')]
            if len(values) != len(columns):
                raise ValueError(f'Invalid COPY row in {name}')
            row = dict(zip(columns, values))
            if fields:
                lookup.append({field: row[field] for field in fields})
            for field in fields:
                observed[field][row[field]] += 1
            nulls.update(field for field, value in row.items() if value is None)
            size += 1
            if not contract or row[contract['column']] is None:
                continue
            raw = row[contract['column']]
            storage = contract['storage']
            if storage == 'calendar_key':
                if not re.fullmatch(r'NG_\d{8}', raw):
                    invalid['malformed'] += 1
                if raw not in calendar:
                    invalid['orphan'] += 1
                else:
                    dates.add(calendar[raw])
                continue
            try:
                parsed = parse_date(raw, storage)
            except ValueError:
                invalid['malformed'] += 1
                continue
            day = parsed.date() if isinstance(parsed, datetime) else parsed
            dates.add(day)
            if name == 'dim_ngay':
                calendar[row['ID_NGAY']] = day
                invalid['key_mismatch'] += row['ID_NGAY'] != day.strftime('NG_%Y%m%d')
                invalid['non_midnight'] += parsed.time() != time()
                expected_fields = str(day.year), str(day.month), str((day.month - 1) // 3 + 1)
                invalid['calendar_parts_mismatch'] += tuple(row[col] for col in ('NAM', 'THANG', 'QUY')) != expected_fields
            elif name == 'qtks_monthly_plan':
                invalid['not_first_of_month'] += day.day != 1

        stats[name] = {'rows': size, 'null_counts': {col: nulls[col] for col in columns}}
        if contract:
            if contract['storage'] == 'calendar_key':
                invalid['orphan'] += 0
            stats[name]['date_audit'] = {'column': contract['column'], 'storage': contract['storage'],
                                         'null_rows': nulls[contract['column']], 'malformed': invalid['malformed'],
                                         'min': min(dates).isoformat() if dates else None, 'max': max(dates).isoformat() if dates else None,
                                         'distinct_dates': len(dates), 'distinct_dates_by_year': dict(sorted(Counter(d.year for d in dates).items())),
                                         **invalid}
        if fields:
            dimensions[name] = {
                'lookup': lookup,
                'values': {field: {'distinct_non_null': len(counts) - (None in counts), 'null_rows': counts[None],
                                   'items': [{'value': value, 'rows': counts[value]} for value in sorted(v for v in counts if v is not None)]}
                           for field, counts in observed.items()},
            }
    return dimensions, stats


def columns_markdown(schema, archive):
    lines = ['# Từ điển cột CNKLHD', '', f'Nguồn schema `{archive}`. Kiểu và tên cột theo PostgreSQL.',
             'Cột `NGAY` dẫn xuất thuộc hợp đồng truy vấn và được mô tả trong `SCHEMA.md`.', '']
    for name, relation in schema.items():
        lines += [f'## `{name}`', '', relation['description'], '', '| Cột | Kiểu | NULL | Khóa | Ý nghĩa |',
                  '|---|---|---|---|---|']
        foreign = {fk['column']: f'`{fk["table"]}.{fk["references"]}`' for fk in relation['foreign_keys']}
        for col in relation['columns']:
            key = 'PK' if col['name'] in relation['primary_key'] else foreign.get(col['name'], '—')
            nullable = {None: 'Theo biểu thức view', True: 'Có', False: 'Không'}[col['nullable']]
            lines.append(f'| `{col["name"]}` | `{col["type"]}` | {nullable} | {key} | {col["description"]} |')
        lines.append('')
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--pg-restore', default='pg_restore')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    ddl, data, count = read_archive(args.pg_restore, args.archive)
    schema = describe(ddl)
    dimensions, stats = profile(data, schema, count)
    meta = {'archive': args.archive.name, 'sha256': hashlib.sha256(args.archive.read_bytes()).hexdigest()}
    args.output.mkdir(parents=True, exist_ok=True)
    for filename, payload in [('schema.json', dict(meta, relations=schema)), ('unique-values.json', dict(meta, tables=dimensions)),
                              ('snapshot-audit.json', dict(meta, tables=stats))]:
        (args.output / filename).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (args.output / 'COLUMNS.md').write_text(columns_markdown(schema, args.archive.name), encoding='utf-8')
    print(f'{len(schema)} relations, {len(dimensions)} fixed dimensions, {sum(t["rows"] for t in stats.values()):,} audited rows')


if __name__ == '__main__':
    main()
