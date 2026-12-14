from datetime import datetime, timedelta, timezone
import logging
import re

from .catalog import CATALOG_VERSION
from .compiler import compile_plan
from .errors import DataUnavailable, ModelUnavailable, PlanInvalid, RejectedSQL
from .plan import validate_plan
from .results import metric_result, records_result


logger = logging.getLogger('cnklhd.demo')
ZONE = timezone(timedelta(hours=7), 'Asia/Ho_Chi_Minh')
SQL_START = re.compile(r'(?is)^\s*(select|insert|update|delete|drop|alter|truncate|grant|revoke|copy|call|with)\b')
SQL_WRITE = re.compile(r'(?is)\b(insert|update|delete|drop|alter|truncate|grant|revoke)\b.{0,80}\b(from|into|table|set)\b')
CLARIFY_OPTIONS = {
    'unit_id': [
        {'value': 'DV_PVCFC', 'label': 'Đạm Cà Mau'},
        {'value': 'DV_PVFCCO', 'label': 'Đạm Phú Mỹ'},
    ],
    'metric_id': [{'value': 'ure_production_actual', 'label': 'Sản lượng sản xuất Urê'}],
    'scenario_id': [
        {'value': 'KB_TT', 'label': 'Thực tế'},
        {'value': 'KB_KH', 'label': 'Kế hoạch'},
    ],
}


def looks_like_sql(question):
    text = question.strip()
    return bool(SQL_START.match(text) or SQL_WRITE.search(text))


def business_today():
    return datetime.now(ZONE).date()


class Service:
    def __init__(self, planner, reader, store, data_mode, clock=None):
        self.planner = planner
        self.reader = reader
        self.store = store
        self.data_mode = data_mode
        self.clock = clock or business_today

    def ask(self, thread_id, question, context_mode, request_id):
        if self.store.get_thread(thread_id) is None:
            return 404, _error(request_id, 'RESOURCE_NOT_FOUND', 'Không tìm thấy đoạn chat.', False)
        business_date = self.clock().isoformat()
        if looks_like_sql(question):
            body = _base(request_id, thread_id, business_date, self.data_mode, 'reject',
                         'Yêu cầu ghi hoặc câu lệnh tự do bị từ chối. Demo chỉ đọc số liệu qua mẫu đã kiểm.')
            return self._finish(thread_id, question, context_mode, body, {}, request_id, 200)
        context = [] if context_mode == 'standalone' else self.store.context(thread_id)
        try:
            plan = validate_plan(self.planner.plan(question, context, business_date))
        except ModelUnavailable as exc:
            body = _error(request_id, 'MODEL_UNAVAILABLE', str(exc), True)
            saved = self._save(thread_id, question, context_mode, 'error', body, {})
            if saved:
                body = {**body, 'turn_id': saved['id']}
            return 502, body
        except PlanInvalid as exc:
            body = _error(request_id, 'PLAN_INVALID', str(exc), False)
            saved = self._save(thread_id, question, context_mode, 'error', body, {})
            if saved:
                body = {**body, 'turn_id': saved['id']}
            return 502, body
        if plan['action'] in ('clarify', 'reject'):
            body = _dialogue(request_id, thread_id, business_date, self.data_mode, plan)
            snapshot = {'pending_field': plan['clarification']['field'], 'reason': plan['clarification']['reason']} if plan['clarification'] else {}
            return self._finish(thread_id, question, context_mode, body, snapshot, request_id, 200)
        try:
            compiled = compile_plan(plan)
            fetched = self.reader.execute(compiled.queries) if compiled.queries else []
        except (PlanInvalid, RejectedSQL) as exc:
            return 502, _error(request_id, 'PLAN_INVALID', str(exc), False)
        except DataUnavailable as exc:
            logger.warning('source unavailable: %s', exc.__class__.__name__)
            return 503, _error(request_id, 'DATA_UNAVAILABLE', 'Chưa đọc được nguồn số liệu.', True)
        rows_by_template = {query.template_id: rows for query, rows in zip(compiled.queries, fetched)}
        if compiled.kind == 'metric':
            answer = metric_result(compiled, rows_by_template, question, self.data_mode)
        else:
            answer = records_result(compiled, fetched[0] if fetched else [])
        body = _base(request_id, thread_id, business_date, self.data_mode, answer['status'], answer['message'])
        body.update({key: answer[key] for key in ('origin', 'scope', 'sources', 'data', 'notes', 'explanation', 'truncated', 'data_gaps', 'next_step')})
        return self._finish(thread_id, question, context_mode, body, _snapshot(plan, answer['status']), request_id, 200)

    def _finish(self, thread_id, question, context_mode, body, snapshot, request_id, status_code):
        saved = self._save(thread_id, question, context_mode, body['status'], body, snapshot)
        if saved is None:
            return 404, _error(request_id, 'RESOURCE_NOT_FOUND', 'Không tìm thấy đoạn chat.', False)
        body = {**body, 'turn_id': saved['id'], 'sequence': saved['sequence'], 'revision': saved['revision']}
        return status_code, body

    def _save(self, thread_id, question, context_mode, status, body, snapshot):
        return self.store.add_turn(thread_id, question, context_mode, status, body, snapshot)


def _snapshot(plan, status):
    if status not in ('ok', 'no_data'):
        return {}
    if plan['action'] == 'metric':
        metric = plan['metric']
        return {
            'metric_id': metric['metric_id'],
            'unit_ids': list(metric['units']),
            'period': {'year': metric['year'], 'month': metric['month']},
            'scenario_id': 'KB_TT',
        }
    record = plan['records']
    return {
        'source_key': record['source_key'],
        'unit_ids': [item['value'] for item in record['filters'] if item['field'] == 'ID_DON_VI' and item['value']],
        'from': record['from'].isoformat() if record['from'] else None,
        'to': record['to'].isoformat() if record['to'] else None,
        'filters': record['filters'],
    }


def _base(request_id, thread_id, business_date, data_mode, status, message):
    return {
        'request_id': request_id,
        'thread_id': thread_id,
        'status': status,
        'message': message,
        'business_date': business_date,
        'dataset_version': data_mode,
        'catalog_version': CATALOG_VERSION,
    }


def _error(request_id, code, message, retryable):
    return {'request_id': request_id, 'error': {'code': code, 'message': message, 'retryable': retryable}}


def _dialogue(request_id, thread_id, business_date, data_mode, plan):
    body = _base(request_id, thread_id, business_date, data_mode, plan['action'], plan['message'])
    body.update({'origin': None, 'scope': None, 'sources': [], 'data': None, 'notes': None, 'explanation': None,
                 'truncated': False, 'data_gaps': [], 'next_step': None})
    if plan['action'] == 'clarify':
        field = plan['clarification']['field']
        body['next_step'] = {
            'kind': 'confirm_scope',
            'field': field,
            'message': plan['message'],
            'options': CLARIFY_OPTIONS.get(field, []),
        }
    return body
