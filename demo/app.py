from pathlib import Path
import re
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, field_validator

from .catalog import CATALOG_VERSION
from .service import _error


STATIC = Path(__file__).resolve().parent / 'static'
REQUEST_ID = re.compile(r'^[A-Za-z0-9_-]{1,80}$')


class ThreadIn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    title: str | None = None

    @field_validator('title')
    @classmethod
    def clean_title(cls, value):
        if value is None:
            return None
        value = value.strip()
        if not 1 <= len(value) <= 100:
            raise ValueError('title')
        return value


class TurnIn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    question: str
    context_mode: str = 'standalone'

    @field_validator('question')
    @classmethod
    def clean_question(cls, value):
        value = value.strip()
        if not 1 <= len(value) <= 1200:
            raise ValueError('question')
        return value

    @field_validator('context_mode')
    @classmethod
    def clean_mode(cls, value):
        if value not in ('standalone', 'follow_up'):
            raise ValueError('context_mode')
        return value


def _request_id(request):
    raw = request.headers.get('x-request-id', '')
    return raw if REQUEST_ID.fullmatch(raw) else str(uuid4())


def create_app(service, capabilities):
    app = FastAPI(title='CNKLHD AI Query', docs_url=None, redoc_url=None)
    app.state.service = service
    app.state.capabilities = capabilities

    @app.middleware('http')
    async def guard(request: Request, call_next):
        request_id = _request_id(request)
        request.state.request_id = request_id
        if request.method == 'POST' and request.url.path.startswith('/api/'):
            body = await request.body()
            if len(body) > 16 * 1024:
                return _json(413, _error(request_id, 'PAYLOAD_TOO_LARGE', 'Nội dung vượt 16 KiB.', False), request_id)
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Request-Id'] = request_id
        return response

    @app.exception_handler(RequestValidationError)
    async def bad_request(request: Request, exc: RequestValidationError):
        request_id = getattr(request.state, 'request_id', None) or _request_id(request)
        return _json(400, _error(request_id, 'BAD_REQUEST', 'Yêu cầu không đúng hợp đồng. Không gửi SQL tự do.', False), request_id)

    @app.get('/health')
    def health(request: Request):
        return {'status': 'ok', 'data_mode': capabilities['data_mode'], 'planner': capabilities['planner']}

    @app.get('/api/v1/ai-query/capabilities')
    def get_capabilities():
        return capabilities

    @app.post('/api/v1/ai-query/threads', status_code=201)
    def create_thread(payload: ThreadIn):
        return service.store.create_thread(payload.title or 'Đoạn chat mới')

    @app.get('/api/v1/ai-query/threads/{thread_id}/turns')
    def list_turns(thread_id: str, request: Request):
        found = service.store.turns(thread_id)
        if found is None:
            return _json(404, _error(request.state.request_id, 'RESOURCE_NOT_FOUND', 'Không tìm thấy đoạn chat.', False), request.state.request_id)
        return found

    @app.post('/api/v1/ai-query/threads/{thread_id}/turns')
    def create_turn(thread_id: str, payload: TurnIn, request: Request):
        status, body = service.ask(thread_id, payload.question, payload.context_mode, request.state.request_id)
        return _json(status, body, request.state.request_id)

    if STATIC.is_dir():
        app.mount('/', StaticFiles(directory=STATIC, html=True), name='ui')
    return app


def _json(status, body, request_id):
    return JSONResponse(body, status_code=status, headers={'Cache-Control': 'no-store', 'X-Request-Id': request_id})


def capabilities_for(settings):
    return {
        'workspace': 'cnklhd_demo',
        'data_mode': settings.data_mode,
        'planner': settings.planner_name,
        'models': list(settings.models),
        'catalog_version': CATALOG_VERSION,
        'history': 'sqlite',
    }
