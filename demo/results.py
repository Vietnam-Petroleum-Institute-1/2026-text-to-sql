import math
from decimal import Decimal, ROUND_HALF_UP

from .catalog import METRICS, SCHEMA, fold


PERIOD_LABELS = {
    'month': 'Tháng',
    'previous_year_month': 'Cùng tháng năm trước',
    'ytd': 'Lũy kế',
    'previous_year_ytd': 'Lũy kế năm trước',
}
COLUMN_LABELS = {
    'NGAY': 'Ngày',
    'GIA_TRI': 'Giá trị',
    'GIA_TRI_SO': 'Giá trị số',
    'ID_DON_VI': 'Nhà máy',
    'ID_SAN_PHAM': 'Sản phẩm',
    'ID_KICH_BAN': 'Kịch bản',
    'ID_DON_VI_TINH': 'Đơn vị tính',
    'ID_LOAI_SAN_LUONG': 'Loại sản lượng',
}


def _quantize(value, places):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    try:
        number = value if isinstance(value, Decimal) else Decimal(str(value))
    except (ArithmeticError, ValueError):
        return None
    if not number.is_finite():
        return None
    quantum = Decimal('1').scaleb(-places)
    return number.quantize(quantum, rounding=ROUND_HALF_UP)


def _vi(number, places):
    quantized = _quantize(number, places)
    if quantized is None:
        return None
    raw = f'{quantized:,.{places}f}'
    return raw.replace(',', 'X').replace('.', ',').replace('X', '.')


def _column(source, name):
    if name == 'NGAY':
        return {'key': name, 'label': 'Ngày', 'type': 'date'}
    info = next((col for col in SCHEMA[source]['columns'] if col['name'] == name), None)
    kind = 'text'
    if info and any(token in info['type'] for token in ('double', 'numeric', 'int', 'bigint', 'smallint')):
        kind = 'number'
    elif info and ('date' in info['type'] or 'timestamp' in info['type']):
        kind = 'date'
    return {'key': name, 'label': COLUMN_LABELS.get(name, name), 'type': kind}


def _cell(value):
    if value is None:
        return None
    if hasattr(value, 'isoformat') and not isinstance(value, str):
        return value.isoformat()
    if isinstance(value, Decimal) or isinstance(value, float):
        number = _quantize(value, 3)
        return None if number is None else format(number, 'f')
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return str(value)


def records_result(compiled, rows):
    limit = compiled.queries[0].limit
    truncated = len(rows) > limit
    visible = rows[:limit]
    columns = compiled.detail['columns']
    source = compiled.detail['source_key']
    data_rows = [{key: _cell(row.get(key)) for key in columns} for row in visible]
    found = len(data_rows)
    return {
        'status': 'ok' if found else 'no_data',
        'message': f'Đọc được {found} dòng phù hợp.' if found else 'Không có dòng phù hợp trong kỳ đã chọn.',
        'origin': 'database',
        'scope': {
            'data_scope_id': 'cnklhd_demo',
            'unit_ids': [item['value'] for item in compiled.detail['filters'] if item['field'] == 'ID_DON_VI' and item['value']],
            'from': compiled.detail['from'],
            'to': compiled.detail['to'],
            'scenario_id': next((item['value'] for item in compiled.detail['filters'] if item['field'] == 'ID_KICH_BAN'), None),
        },
        'sources': [{'source_key': source, 'role': 'data'}],
        'data': {'records': {'columns': [_column(source, key) for key in columns], 'rows': data_rows}},
        'notes': None,
        'explanation': None,
        'truncated': truncated,
        'data_gaps': [] if found else [{
            'code': 'no_matching_rows',
            'source_key': source,
            'message': 'Truy vấn thành công nhưng không có dòng khớp bộ lọc và kỳ.',
        }],
        'next_step': None if found else {
            'kind': 'offer_other_period',
            'message': 'Hãy thử nhà máy, sản phẩm hoặc tháng khác.',
        },
    }


def _period_payload(row, start, end, from_year):
    expected = (end - start).days + 1
    found = int(row.get('days_found') or 0)
    valid = int(row.get('days_with_value') or 0)
    observed = int(row.get('rows_found') or 0)
    number = _quantize(row.get('tonnes'), 3) if row else None
    duplicate = observed > found or valid > expected
    if start.year < from_year:
        status, value = 'unsupported_grain', None
    elif duplicate:
        status, value = 'ambiguous', None
    elif row and row.get('tonnes') is not None and number is None:
        status, value = 'invalid', None
    elif not valid:
        status, value = 'missing', None
    elif valid < expected:
        status, value = 'partial', number
    else:
        status, value = 'complete', number
    return {
        'from': start.isoformat(),
        'to': end.isoformat(),
        'value': None if value is None else format(value, 'f'),
        'coverage_status': status,
        'days_with_value': valid,
        'days_expected': expected,
    }


def _compare(current, previous):
    if current['coverage_status'] != 'complete' or previous['coverage_status'] != 'complete':
        return None
    if current['value'] is None or previous['value'] is None:
        return None
    now, base = Decimal(current['value']), Decimal(previous['value'])
    delta = now - base
    percent = None if base == 0 else _quantize(delta / base * Decimal(100), 2)
    return {'delta': format(delta, 'f'), 'percent': None if percent is None else format(percent, 'f')}


def _lead_sentence(question, unit):
    folded = fold(question)
    lead = 'ytd' if 'luy ke' in folded else 'month'
    period = unit['periods'][lead]
    label = unit['label']
    if period['value'] is None:
        return f'Chưa có số liệu hợp lệ cho {label}.'
    amount = _vi(period['value'], 3)
    if lead == 'ytd':
        mark = ' · Tạm tính' if period['coverage_status'] == 'partial' else ''
        return (f"Lũy kế Urê {label} đến tháng {unit['month']}/{unit['year']} là {amount} tấn · "
                f"{period['days_with_value']}/{period['days_expected']} ngày{mark}.")
    month = unit['periods']['month']
    sentence = f"Sản lượng Urê {label} tháng {unit['month']}/{unit['year']} là {amount} tấn"
    comparison = unit['comparisons']['month']
    if comparison and comparison['percent'] is not None:
        percent = Decimal(comparison['percent'])
        sign = '+' if percent > 0 else ''
        sentence += f", {sign}{_vi(percent, 2)}% cùng kỳ"
    if month['coverage_status'] == 'partial':
        sentence += f" · Tạm tính {month['days_with_value']}/{month['days_expected']} ngày"
    return sentence + '.'


def metric_result(compiled, rows_by_template, question, data_mode):
    spec = METRICS[compiled.detail['metric_id']]
    observed = {(row['unit_id'], row['kind']): row for row in rows_by_template.get('metric_ure', [])}
    units = []
    for unit_id in compiled.detail['units']:
        periods = {}
        for kind, start, end in compiled.detail['periods']:
            periods[kind] = _period_payload(observed.get((unit_id, kind), {}), start, end, spec['from_year'])
        units.append({
            'unit_id': unit_id,
            'label': spec['units'][unit_id],
            'measure_unit_id': spec['measure_unit_id'],
            'year': compiled.detail['year'],
            'month': compiled.detail['month'],
            'periods': periods,
            'comparisons': {
                'month': _compare(periods['month'], periods['previous_year_month']),
                'ytd': _compare(periods['ytd'], periods['previous_year_ytd']),
            },
        })
    lead = 'ytd' if 'luy ke' in fold(question) else 'month'
    found = any(unit['periods'][lead]['value'] is not None for unit in units)
    message = ' '.join(_lead_sentence(question, unit) for unit in units)
    if not found and data_mode == 'fixture':
        message += ' Bộ fixture local chỉ có sản lượng Urê Đạm Cà Mau tháng 6/2026.'
    gaps = []
    for unit in units:
        period = unit['periods'][lead]
        if period['coverage_status'] == 'partial':
            gaps.append({
                'code': 'missing_observations',
                'source_key': spec['source_key'],
                'unit_id': unit['unit_id'],
                'message': f"{unit['label']} có số {period['days_with_value']}/{period['days_expected']} ngày.",
                'days_with_value': period['days_with_value'],
                'days_expected': period['days_expected'],
            })
        elif period['value'] is None:
            gaps.append({
                'code': {
                    'missing': 'no_matching_rows',
                    'invalid': 'no_numeric_values',
                    'ambiguous': 'metric_rule_pending',
                }.get(period['coverage_status'], 'missing_observations'),
                'source_key': spec['source_key'],
                'unit_id': unit['unit_id'],
                'message': f"Chưa có số hợp lệ cho {unit['label']} ở kỳ được hỏi.",
                'coverage_status': period['coverage_status'],
            })
        if lead == 'month' and 'cung ky' in fold(question) and unit['comparisons']['month'] is None:
            gaps.append({
                'code': 'comparison_unavailable',
                'source_key': spec['source_key'],
                'unit_id': unit['unit_id'],
                'message': 'Chưa đủ hai kỳ hoàn chỉnh để tính tỷ lệ cùng kỳ.',
            })
    notes = None
    explanation = None
    note_rows = rows_by_template.get('notes')
    if compiled.detail['include_notes']:
        items = []
        for row in (note_rows or [])[:20]:
            excerpt = str(row.get('note_content') or '').strip()
            items.append({
                'report_date': _cell(row.get('report_date')),
                'factory': row.get('factory'),
                'report_code': row.get('report_code'),
                'code_id': row.get('code_id'),
                'excerpt': excerpt[:1600],
            })
        notes = {'status': 'available' if items else 'no_matching_note', 'truncated': len(note_rows or []) > 20, 'items': items}
        if compiled.detail['explanation_requested']:
            if items:
                explanation = {'status': 'supported', 'evidence': [{
                    'evidence_id': f"report_notes:{item['code_id']}",
                    'source_key': 'report_notes',
                    'source_ref': f"{item['report_code']}:{item['code_id']}",
                    'excerpt': item['excerpt'][:400],
                } for item in items[:6]]}
            else:
                explanation = {'status': 'insufficient_evidence', 'evidence': []}
                gaps.append({
                    'code': 'cause_evidence_missing',
                    'source_key': 'report_notes',
                    'message': 'Chưa có ghi chú khớp nhà máy và kỳ. Số liệu vẫn được tính từ fact nếu có.',
                })
                message += ' Chưa đủ ghi chú nguồn để giải thích nguyên nhân.'
    next_step = None
    if any(gap['code'] == 'cause_evidence_missing' for gap in gaps):
        next_step = {'kind': 'provide_evidence', 'message': 'Cần ghi chú theo ngày và nhà máy để đối chiếu nguyên nhân.'}
    elif not found:
        next_step = {'kind': 'offer_other_period', 'message': 'Hãy chọn tháng từ năm 2025 trở đi hoặc nhà máy khác.'}
    elif any(gap['code'] == 'missing_observations' for gap in gaps):
        next_step = {'kind': 'complete_source', 'message': 'Kỳ chưa đủ ngày. Số đang hiển thị là tạm tính.'}
    sources = [
        {'source_key': spec['source_key'], 'role': 'data'},
        {'source_key': 'dim_ngay', 'role': 'calendar'},
    ]
    if compiled.detail['include_notes']:
        sources.append({'source_key': spec['notes_source'], 'role': 'notes'})
    return {
        'status': 'ok' if found else 'no_data',
        'message': message,
        'origin': 'database',
        'scope': {
            'data_scope_id': 'cnklhd_demo',
            'unit_ids': list(compiled.detail['units']),
            'from': compiled.detail['from'],
            'to': compiled.detail['to'],
            'scenario_id': compiled.detail['scenario_id'],
        },
        'sources': sources,
        'data': {'metric': {'metric_id': compiled.detail['metric_id'], 'units': [
            {key: value for key, value in unit.items() if key not in ('year', 'month')} for unit in units
        ]}},
        'notes': notes,
        'explanation': explanation,
        'truncated': False,
        'data_gaps': gaps[:10],
        'next_step': next_step,
    }
