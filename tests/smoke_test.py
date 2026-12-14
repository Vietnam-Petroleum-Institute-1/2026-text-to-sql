from datetime import date
import json
from pathlib import Path
import tempfile
import unittest

from fastapi.testclient import TestClient

from demo.app import create_app
from demo.catalog import CATALOG_VERSION
from demo.compiler import assert_select, compile_plan
from demo.errors import ModelUnavailable, PlanInvalid, RejectedSQL
from demo.planner import SYSTEM_PROMPT, FixturePlanner, OpenRouterPlanner, TransportError
from demo.reader import FixtureReader
from demo.service import Service, looks_like_sql
from demo.plan import validate_plan
from demo.store import HistoryStore


QUESTION = 'Sản lượng Urê Đạm Cà Mau tháng 6/2026?'
VALID_METRIC = {
    'action': 'metric',
    'message': 'Đọc sản lượng Urê.',
    'clarification': None,
    'records': None,
    'metric': {
        'metric_id': 'ure_production_actual',
        'period': {'year': 2026, 'month': 6},
        'units': ['DV_PVCFC'],
        'include_notes': False,
        'explanation_requested': False,
    },
}


class ExplodingPlanner:
    def plan(self, question, context, business_date):
        raise AssertionError('planner không được gọi')


class StubPlanner:
    def __init__(self, payload):
        self.payload = payload
        self.calls = 0

    def plan(self, question, context, business_date):
        self.calls += 1
        return self.payload


def demo_app(planner=None, reader=None):
    folder = tempfile.TemporaryDirectory()
    store = HistoryStore(Path(folder.name) / 'history.sqlite')
    reader = reader or FixtureReader()
    planner = planner or FixturePlanner()
    service = Service(planner, reader, store, 'fixture', clock=lambda: date(2026, 12, 9))
    capabilities = {
        'workspace': 'cnklhd_demo', 'data_mode': 'fixture', 'planner': 'fixture',
        'models': ['openrouter/free', 'google/gemma-4-31b-it:free', 'meta-llama/llama-3.3-70b-instruct:free'],
        'catalog_version': CATALOG_VERSION, 'history': 'sqlite',
    }
    return create_app(service, capabilities), reader, planner, store, folder


class DemoSmokeTest(unittest.TestCase):
    def setUp(self):
        self.app, self.reader, self.planner, self.store, self.folder = demo_app()
        self.addCleanup(self.folder.cleanup)
        self.client = TestClient(self.app)
        created = self.client.post('/api/v1/ai-query/threads', json={})
        self.assertEqual(created.status_code, 201)
        self.thread = created.json()['id']

    def ask(self, question, mode='standalone'):
        return self.client.post(
            f'/api/v1/ai-query/threads/{self.thread}/turns',
            json={'question': question, 'context_mode': mode},
        )

    def test_metric_question_returns_value_and_table(self):
        response = self.ask(QUESTION)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        unit = body['data']['metric']['units'][0]
        self.assertEqual(body['status'], 'ok')
        self.assertEqual(unit['periods']['month']['value'], '86322.330')
        self.assertEqual(unit['comparisons']['month']['percent'], '7.19')
        self.assertIn('86.322,330', body['message'])
        self.assertIn('7,19', body['message'])
        self.assertEqual(body['scope']['unit_ids'], ['DV_PVCFC'])
        self.assertEqual(body['scope']['from'], '2026-06-01')
        self.assertNotIn('SELECT', json.dumps(body))
        self.assertTrue(self.reader.calls)
        self.assertTrue(all(query.template_id == 'metric_ure' for query in self.reader.calls[0]))

    def test_follow_up_reuses_thread_context(self):
        self.ask(QUESTION)
        response = self.ask('Còn lũy kế?', 'follow_up')
        body = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body['status'], 'ok')
        self.assertIn('455.688,283', body['message'])
        self.assertIn('179/181', body['message'])
        self.assertIn('Tạm tính', body['message'])
        self.assertNotIn('%', body['message'])
        self.assertIsNone(body['data']['metric']['units'][0]['comparisons']['ytd'])
        history = self.client.get(f'/api/v1/ai-query/threads/{self.thread}/turns')
        self.assertEqual([item['question'] for item in history.json()['items']], [QUESTION, 'Còn lũy kế?'])
        self.assertNotIn(QUESTION, json.dumps(self.store.context(self.thread)[0] | {}))
        self.assertEqual(self.store.context(self.thread)[0]['unit_ids'], ['DV_PVCFC'])
        self.assertTrue(str(self.store.path).endswith('history.sqlite'))
        self.assertFalse(any('turns' in query.sql.lower() for batch in self.reader.calls for query in batch))

    def test_missing_unit_asks_one_field_without_reading(self):
        response = self.ask('Sản lượng Urê tháng 6/2026')
        body = response.json()
        self.assertEqual(body['status'], 'clarify')
        self.assertEqual(body['next_step']['field'], 'unit_id')
        self.assertEqual(body['next_step']['kind'], 'confirm_scope')
        self.assertEqual([item['value'] for item in body['next_step']['options']], ['DV_PVCFC', 'DV_PVFCCO'])
        self.assertEqual(self.reader.calls, [])

    def test_missing_notes_still_returns_numbers(self):
        self.ask(QUESTION)
        response = self.ask('Vì sao tăng?', 'follow_up')
        body = response.json()
        self.assertEqual(body['status'], 'ok')
        self.assertEqual(body['data']['metric']['units'][0]['periods']['month']['value'], '86322.330')
        self.assertEqual(body['notes']['status'], 'no_matching_note')
        self.assertEqual(body['explanation']['status'], 'insufficient_evidence')
        self.assertEqual(body['explanation']['evidence'], [])
        self.assertTrue(any(gap['code'] == 'cause_evidence_missing' for gap in body['data_gaps']))
        self.assertIn('Chưa đủ ghi chú', body['message'])

    def test_user_sql_and_model_sql_are_rejected(self):
        blocked = self.ask("DELETE FROM fact_san_luong WHERE ID_DON_VI = 'DV_PVCFC'")
        self.assertEqual(blocked.status_code, 200)
        self.assertEqual(blocked.json()['status'], 'reject')
        self.assertEqual(self.reader.calls, [])

        extra = self.client.post(
            f'/api/v1/ai-query/threads/{self.thread}/turns',
            json={'question': 'Sản lượng Urê', 'sql': 'DROP TABLE fact_san_luong'},
        )
        self.assertEqual(extra.status_code, 400)
        self.assertEqual(extra.json()['error']['code'], 'BAD_REQUEST')
        self.assertEqual(self.reader.calls, [])

    def test_invalid_plan_does_not_read(self):
        app, reader, planner, store, folder = demo_app(StubPlanner({
            'action': 'records', 'message': 'chạy lệnh', 'sql': 'DROP TABLE fact_san_luong',
            'clarification': None, 'records': None, 'metric': None,
        }))
        self.addCleanup(folder.cleanup)
        client = TestClient(app)
        thread = client.post('/api/v1/ai-query/threads', json={}).json()['id']
        response = client.post(f'/api/v1/ai-query/threads/{thread}/turns', json={'question': 'Sản lượng Urê Đạm Cà Mau tháng 6/2026?'})
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()['error']['code'], 'PLAN_INVALID')
        self.assertEqual(reader.calls, [])
        self.assertEqual(planner.calls, 1)

    def test_model_unavailable_lists_models_and_skips_reader(self):
        def transport(url, headers, body, timeout):
            del url, headers, timeout
            return 503, b''

        planner = OpenRouterPlanner('test-key', ('openrouter/free', 'google/gemma-4-31b-it:free'), 'https://openrouter.ai/api/v1', 1, transport)
        app, reader, _, _, folder = demo_app(planner)
        self.addCleanup(folder.cleanup)
        client = TestClient(app)
        thread = client.post('/api/v1/ai-query/threads', json={}).json()['id']
        response = client.post(f'/api/v1/ai-query/threads/{thread}/turns', json={'question': QUESTION})
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()['error']['code'], 'MODEL_UNAVAILABLE')
        self.assertIn('openrouter/free', response.json()['error']['message'])
        self.assertIn('google/gemma-4-31b-it:free', response.json()['error']['message'])
        self.assertEqual(reader.calls, [])

    def test_write_sql_never_reaches_planner(self):
        app, reader, _, _, folder = demo_app(ExplodingPlanner())
        self.addCleanup(folder.cleanup)
        client = TestClient(app)
        thread = client.post('/api/v1/ai-query/threads', json={}).json()['id']
        response = client.post(
            f'/api/v1/ai-query/threads/{thread}/turns',
            json={'question': 'UPDATE fact_san_luong SET "GIA_TRI" = 0'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'reject')
        self.assertEqual(reader.calls, [])


class PlannerAndSqlTest(unittest.TestCase):
    def test_model_order_and_json_validation(self):
        seen = []

        def transport(url, headers, body, timeout):
            del url, timeout
            payload = json.loads(body.decode())
            seen.append(payload['model'])
            self.assertNotIn('secret-key', body.decode())
            self.assertNotIn('SELECT', body.decode())
            self.assertTrue(headers['Authorization'].endswith('secret-key'))
            self.assertNotIn('SELECT', SYSTEM_PROMPT)
            if payload['model'] == 'meta-llama/llama-3.3-70b-instruct:free':
                raise TransportError(0, 'timeout')
            if payload['model'] == 'openrouter/free':
                return 200, json.dumps({'choices': [{'message': {'content': 'không phải json'}}]}).encode()
            return 200, json.dumps({'choices': [{'message': {'content': json.dumps(VALID_METRIC)}}]}).encode()

        planner = OpenRouterPlanner(
            'secret-key',
            ('meta-llama/llama-3.3-70b-instruct:free', 'openrouter/free', 'google/gemma-4-31b-it:free'),
            'https://openrouter.ai/api/v1', 1, transport,
        )
        plan = planner.plan('Sản lượng Urê', [], '2026-12-09')
        self.assertEqual(plan['action'], 'metric')
        self.assertEqual(seen, [
            'meta-llama/llama-3.3-70b-instruct:free',
            'openrouter/free',
            'openrouter/free',
            'google/gemma-4-31b-it:free',
        ])

        def down(url, headers, body, timeout):
            del url, headers, body, timeout
            return 503, b''

        failed = OpenRouterPlanner('secret-key', ('openrouter/free',), 'https://openrouter.ai/api/v1', 1, down)
        with self.assertRaises(ModelUnavailable) as caught:
            failed.plan('Sản lượng', [], '2026-12-09')
        self.assertIn('openrouter/free', str(caught.exception))

        def garbage(url, headers, body, timeout):
            del url, headers, body, timeout
            return 200, json.dumps({'choices': [{'message': {'content': '{"action":"drop"}'}}]}).encode()

        invalid = OpenRouterPlanner('secret-key', ('openrouter/free',), 'https://openrouter.ai/api/v1', 1, garbage)
        with self.assertRaises(PlanInvalid):
            invalid.plan('Sản lượng', [], '2026-12-09')

        def empty(url, headers, body, timeout):
            del url, headers, body, timeout
            return 200, json.dumps({'choices': [{'message': {'content': None, 'reasoning': 'suy luận chưa xong'}}]}).encode()

        blank = OpenRouterPlanner('secret-key', ('openrouter/free',), 'https://openrouter.ai/api/v1', 1, empty)
        with self.assertRaises(ModelUnavailable):
            blank.plan('sản lượng ngày 4/7/2026', [], '2026-12-09')

    def test_clarify_json_with_extra_branches_is_normalized(self):
        plan = validate_plan({
            'action': 'clarify',
            'message': 'Bạn muốn xem nhà máy nào?',
            'clarification': {'field': 'unit_id', 'reason': 'missing'},
            'records': [],
            'metric': {'metric_id': 'ure_production_actual', 'units': ['DV_PVCFC', 'DV_PVFCCO']},
        })
        self.assertEqual(plan['action'], 'clarify')
        self.assertEqual(plan['clarification']['field'], 'unit_id')
        self.assertIsNone(plan['metric'])
        self.assertIsNone(plan['records'])

    def test_templates_bind_parameters_and_reject_free_sql(self):
        plan = validate_plan(VALID_METRIC)
        compiled = compile_plan(plan)
        sql = compiled.queries[0].sql
        self.assertTrue(sql.startswith('WITH'))
        self.assertIn('fact_san_luong', sql)
        self.assertIn('SP_URE', sql)
        self.assertNotIn('DV_PVCFC', sql)
        self.assertIn(['DV_PVCFC'], list(compiled.queries[0].params))
        self.assertNotIn(';', sql)
        assert_select(sql)

        records = validate_plan({
            'action': 'records',
            'message': 'Đọc dòng sản lượng.',
            'clarification': None,
            'records': {
                'source_key': 'fact_san_luong',
                'columns': ['NGAY', 'GIA_TRI'],
                'filters': [{'field': 'ID_SAN_PHAM', 'value': 'SP_URE'}],
                'from': '2026-06-01',
                'to': '2026-06-30',
                'limit': 25,
            },
            'metric': None,
        })
        statement = compile_plan(records).queries[0]
        self.assertIn('JOIN public."dim_ngay"', statement.sql)
        self.assertIn('t."ID_SAN_PHAM" = %s', statement.sql)
        self.assertNotIn('SP_URE', statement.sql)
        self.assertEqual(statement.params[0], 'SP_URE')
        self.assertEqual(statement.params[1:3], (date(2026, 6, 1), date(2026, 6, 30)))

        legacy = validate_plan({
            'action': 'records', 'message': 'Đọc báo cáo cũ.', 'clarification': None, 'metric': None,
            'records': {
                'source_key': 'bao_cao_san_luong_ton_kho',
                'columns': ['NGAY', 'gia_tri'],
                'filters': [{'field': 'nha_may', 'value': "Nhà máy'; DROP TABLE fact_san_luong;--"}],
                'from': '2026-06-01', 'to': '2026-06-08', 'limit': 5,
            },
        })
        legacy_sql = compile_plan(legacy).queries[0]
        self.assertIn("to_date", legacy_sql.sql)
        self.assertNotIn('DROP', legacy_sql.sql)
        self.assertIn('DROP', legacy_sql.params[0])

        for raw in ('DELETE FROM fact_san_luong', 'SELECT 1; DROP TABLE t', 'WITH w AS (SELECT 1) INSERT INTO t SELECT 1'):
            with self.assertRaises(RejectedSQL):
                assert_select(raw)
        self.assertTrue(looks_like_sql('UPDATE fact_san_luong SET "GIA_TRI" = 0'))
        self.assertFalse(looks_like_sql(QUESTION))

        with self.assertRaises(PlanInvalid):
            validate_plan({**VALID_METRIC, 'metric': {**VALID_METRIC['metric'], 'units': ['DV_BSR']}})
        with self.assertRaises(PlanInvalid):
            validate_plan({
                'action': 'records', 'message': 'đọc', 'clarification': None, 'metric': None,
                'records': {'source_key': 'data_entry_auth', 'columns': ['password_hash'], 'filters': [], 'limit': 1},
            })
        with self.assertRaises(PlanInvalid):
            validate_plan({
                'action': 'records', 'message': 'đọc', 'clarification': None, 'metric': None,
                'records': {
                    'source_key': 'fact_san_luong', 'columns': ['NGAY'], 'filters': [],
                    'from': '2026-6-1', 'to': '2026-06-02', 'limit': 1,
                },
            })


if __name__ == '__main__':
    unittest.main()
