import json
import unicodedata

from .config import DOCS
from .errors import PlanInvalid


SCHEMA_PACKAGE = json.loads((DOCS / 'schema.json').read_text(encoding='utf-8'))
PROFILE = json.loads((DOCS / 'unique-values.json').read_text(encoding='utf-8'))
if SCHEMA_PACKAGE['sha256'] != PROFILE['sha256']:
    raise RuntimeError('schema.json và unique-values.json phải cùng một bản dump.')

SCHEMA = SCHEMA_PACKAGE['relations']
CATALOG_VERSION = SCHEMA_PACKAGE['sha256']

# Nguồn quản trị và view tương thích không mở cho planner.
CLOSED = {'data_entry_auth', 'qtks_monthly_plan_history', 'qtks_plan_calendar', 'qtks_plan_fact'}
LEGACY_COLUMNS = {
    'report_products': 'report_date factory indicator product value unit_code code_id report_code',
    'report_capacity': 'report_date factory indicator value unit_code code_id report_code',
    'report_notes': 'report_date factory note_content code_id report_code',
    'reports': 'report_date report_code report_title',
    'bao_cao_san_luong_ton_kho': 'ngay nha_may chi_tieu san_pham gia_tri don_vi',
    'qtks_monthly_plan': 'month indicator_id value version',
    'qtks_plan_indicator': 'id unit_code unit_label product_code label measure_unit source_system sort_order',
}
LEGACY_FILTERS = {
    'bao_cao_san_luong_ton_kho': ('nha_may', 'chi_tieu', 'san_pham', 'don_vi'),
    'report_products': ('factory', 'indicator', 'product', 'unit_code'),
    'report_capacity': ('factory', 'indicator', 'unit_code'),
    'report_notes': ('factory',),
    'qtks_monthly_plan': ('indicator_id',),
    'qtks_plan_indicator': ('id', 'unit_code', 'unit_label', 'product_code', 'label', 'measure_unit', 'source_system'),
}
QTKS_COLUMNS = frozenset({'month', 'indicator_id', 'value', 'version'})
TEXT_LIMIT = frozenset({'note_content', 'GIA_TRI_VAN_BAN', 'report_title'})

SOURCES = {}
for name, info in SCHEMA.items():
    if name in CLOSED or name not in set(LEGACY_COLUMNS) and not name.startswith(('dim_', 'fact_')):
        continue
    columns = [col['name'] for col in info['columns']]
    columns += [col['name'] for col in info.get('derived_columns', [])]
    if name in LEGACY_COLUMNS:
        allowed = LEGACY_COLUMNS[name].split()
        if name == 'bao_cao_san_luong_ton_kho':
            allowed = [*allowed, 'NGAY']
        columns = [col for col in columns if col in allowed]
    SOURCES[name] = tuple(dict.fromkeys(columns))

FILTERS = {}
for table, columns in SOURCES.items():
    mapped = {}
    profile = PROFILE['tables'].get(table, {})
    for col in profile.get('values', {}):
        if col in columns:
            mapped[col] = (table, col)
    for fk in SCHEMA[table]['foreign_keys']:
        if fk['table'] in PROFILE['tables'] and fk['column'] in columns:
            mapped[fk['column']] = (fk['table'], fk['references'])
    for col in LEGACY_FILTERS.get(table, ()):
        mapped.setdefault(col, None)
    FILTERS[table] = mapped

# Nhãn hiển thị đã chốt trong SCHEMA.md. Mã vẫn phải có trong unique-values.
UNIT_LABELS = {'DV_PVCFC': 'Đạm Cà Mau', 'DV_PVFCCO': 'Đạm Phú Mỹ', 'DV_BSR': 'BSR', 'DV_PVGAS': 'PVGAS'}
NOTE_FACTORIES = {'DV_PVCFC': 'Đạm Cà Mau', 'DV_PVFCCO': 'Đạm Phú Mỹ'}
ALIASES = (
    ('dam ca mau', 'DV_PVCFC', 'dim_don_vi'),
    ('ca mau', 'DV_PVCFC', 'dim_don_vi'),
    ('pvcfc', 'DV_PVCFC', 'dim_don_vi'),
    ('dam phu my', 'DV_PVFCCO', 'dim_don_vi'),
    ('phu my', 'DV_PVFCCO', 'dim_don_vi'),
    ('pvfcco', 'DV_PVFCCO', 'dim_don_vi'),
    ('dung quat', 'DV_BSR', 'dim_don_vi'),
    ('ure', 'SP_URE', 'dim_san_pham'),
    ('thuc te', 'KB_TT', 'dim_kich_ban'),
    ('ke hoach', 'KB_KH', 'dim_kich_ban'),
    ('san luong san xuat', 'LSL_SLSX', 'dim_loai_san_luong'),
    ('tan', 'DVT_TAN', 'dim_don_vi_tinh'),
)

METRICS = {
    'ure_production_actual': {
        'label': 'Sản lượng sản xuất Urê thực tế',
        'source_key': 'fact_san_luong',
        'value_column': 'GIA_TRI',
        'grain': 'day',
        'measure_unit_id': 'DVT_TAN',
        'scenario_id': 'KB_TT',
        'product_id': 'SP_URE',
        'output_id': 'LSL_SLSX',
        'source_component': None,
        'from_year': 2025,
        'units': {'DV_PVCFC': 'Đạm Cà Mau', 'DV_PVFCCO': 'Đạm Phú Mỹ'},
        'periods': ('month', 'previous_year_month', 'ytd', 'previous_year_ytd'),
        'notes_source': 'report_notes',
    }
}


def fold(value):
    text = unicodedata.normalize('NFD', value.casefold().replace('đ', 'd').replace('Đ', 'd'))
    return ''.join(char for char in text if unicodedata.category(char) != 'Mn')


def quote_ident(name):
    if not isinstance(name, str) or not name.replace('_', '').isalnum():
        raise PlanInvalid('Tên cột hoặc nguồn không hợp lệ.')
    return '"' + name.replace('"', '""') + '"'


def known_value(table, column, value):
    if value is None:
        return None
    if not isinstance(value, str) or not value or len(value) > 160 or '\x00' in value:
        raise PlanInvalid('Giá trị lọc phải là chuỗi hoặc null.')
    target = FILTERS[table][column]
    if target:
        vocabulary, field = target
        try:
            items = PROFILE['tables'][vocabulary]['values'][field]['items']
        except KeyError:
            raise PlanInvalid('Danh mục dim không có cột được chiếu.') from None
        if not any(item['value'] == value for item in items):
            raise PlanInvalid(f'Mã {value} chưa có trong {vocabulary}.{field}.')
    return value


def _matched_rows(question):
    words = ' ' + ' '.join(''.join(char if char.isalnum() or char == '_' else ' ' for char in fold(question)).split()) + ' '
    found = {}
    for table, data in PROFILE['tables'].items():
        fields = [col for col in data.get('values', {}) if col.startswith(('ID_', 'TEN_', 'MA_')) or col == 'LOAI_SAN_LUONG']
        rows = []
        for row in data.get('lookup', []):
            if any(row.get(col) and len(str(row[col]).strip()) >= 2 and
                   ' ' + ' '.join(fold(str(row[col])).split()) + ' ' in words for col in fields):
                rows.append({col: row.get(col) for col in fields})
            if len(rows) == 12:
                break
        if rows:
            found[table] = rows
    return found


def prompt_catalog(question):
    folded = ' ' + fold(question) + ' '
    aliases = [{'phrase': phrase, 'code': code, 'dimension': table}
               for phrase, code, table in ALIASES if phrase in folded]
    sources = []
    for name, columns in SOURCES.items():
        info = SCHEMA[name]
        sources.append({
            'source_key': name,
            'description': info['description'],
            'columns': list(columns),
            'filters': list(FILTERS[name]),
            'time': info.get('time', {}).get('storage'),
        })
    facts = [item for item in sources if item['source_key'].startswith('fact_')]
    mentioned = [item for item in facts if fold(item['source_key']).replace('_', ' ') in folded]
    if not mentioned:
        mentioned = [item for item in facts if item['source_key'] == 'fact_san_luong']
    return {
        'metrics': [{
            'metric_id': key,
            'label': spec['label'],
            'units': [{'value': unit, 'label': label} for unit, label in spec['units'].items()],
            'scenario_id': spec['scenario_id'],
            'measure_unit_id': spec['measure_unit_id'],
            'from_year': spec['from_year'],
            'periods': list(spec['periods']),
        } for key, spec in METRICS.items()],
        'candidate_facts': mentioned[:3],
        'source_keys': [name for name in SOURCES if not name.startswith('fact_') or name in {item['source_key'] for item in mentioned[:3]}],
        'matched_codes': _matched_rows(question),
        'aliases': aliases[:12],
        'closed_sources': sorted(CLOSED),
    }
