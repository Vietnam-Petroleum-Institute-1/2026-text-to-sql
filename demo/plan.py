from datetime import date

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .catalog import FILTERS, METRICS, QTKS_COLUMNS, SOURCES, known_value
from .errors import PlanInvalid


class Clarification(BaseModel):
    model_config = ConfigDict(extra='forbid')
    field: str
    reason: str


class FilterItem(BaseModel):
    model_config = ConfigDict(extra='forbid')
    field: str
    value: str | None = None


class RecordsBody(BaseModel):
    model_config = ConfigDict(extra='forbid', populate_by_name=True)
    source_key: str
    columns: list[str]
    filters: list[FilterItem] = Field(default_factory=list)
    date_from: str | None = Field(default=None, alias='from')
    date_to: str | None = Field(default=None, alias='to')
    limit: int = 25


class PeriodBody(BaseModel):
    model_config = ConfigDict(extra='forbid')
    year: int
    month: int


class MetricBody(BaseModel):
    model_config = ConfigDict(extra='forbid')
    metric_id: str
    period: PeriodBody
    units: list[str]
    include_notes: bool
    explanation_requested: bool


class PlannerOutput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    action: str
    message: str
    clarification: Clarification | None
    records: RecordsBody | None
    metric: MetricBody | None


CLARIFY_FIELDS = frozenset({'unit_id', 'metric_id', 'period', 'scenario_id', 'comparison_basis'})


def iso_date(value):
    if not isinstance(value, str):
        raise PlanInvalid('Ng√†y ph·∫£i theo d·∫°ng YYYY-MM-DD.')
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise PlanInvalid('Ng√†y ph·∫£i theo d·∫°ng YYYY-MM-DD.') from None
    if parsed.isoformat() != value or not 1900 <= parsed.year <= 2100:
        raise PlanInvalid('Ng√†y ph·∫£i theo d·∫°ng YYYY-MM-DD trong kho·∫£ng 1900‚Äì2100.')
    return parsed


def _message(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 320:
        raise PlanInvalid('message ph·∫£i t·ª´ 1 ƒë·∫øn 320 k√Ω t·ª±.')
    return value.strip()


def _check_exclusive(plan, used):
    slots = {'clarification': plan.clarification, 'records': plan.records, 'metric': plan.metric}
    for name, value in slots.items():
        if name == used and value is None:
            raise PlanInvalid(f'Nh√°nh {plan.action} thi·∫øu {used}.')
        if name != used and value is not None:
            raise PlanInvalid('Ch·ªâ m·ªôt nh√°nh clarification, records ho·∫∑c metric ƒë∆∞·ª£c c√≥ d·ªØ li·ªáu.')


def _records(body):
    source = body.source_key
    if source not in SOURCES:
        raise PlanInvalid('Ngu·ªìn n·∫±m ngo√†i danh m·ª•c ƒë·ªçc.')
    columns = body.columns
    allowed = SOURCES[source]
    if (not 1 <= len(columns) <= 10 or len(set(columns)) != len(columns) or
            any(col not in allowed for col in columns)):
        raise PlanInvalid('C·ªôt n·∫±m ngo√†i danh m·ª•c ho·∫∑c b·ªã l·∫∑p.')
    if source == 'qtks_monthly_plan' and not set(columns) <= QTKS_COLUMNS:
        raise PlanInvalid('K·∫ø ho·∫°ch th√°ng ch·ªâ m·ªü month, indicator_id, value v√† version.')
    if not 1 <= body.limit <= 100:
        raise PlanInvalid('Gi·ªõi h·∫°n d√≤ng ph·∫£i t·ª´ 1 ƒë·∫øn 100.')
    if len(body.filters) > 8 or len({item.field for item in body.filters}) != len(body.filters):
        raise PlanInvalid('T·ªëi ƒëa 8 l·ªçc v√† m·ªói c·ªôt ch·ªâ m·ªôt l·∫ßn.')
    filters = []
    for item in body.filters:
        if item.field not in FILTERS[source]:
            raise PlanInvalid('C·ªôt l·ªçc n·∫±m ngo√†i danh m·ª•c.')
        filters.append({'field': item.field, 'value': known_value(source, item.field, item.value)})
    start = iso_date(body.date_from) if body.date_from is not None else None
    end = iso_date(body.date_to) if body.date_to is not None else None
    return {
        'source_key': source,
        'columns': columns,
        'filters': filters,
        'from': start,
        'to': end,
        'limit': body.limit,
    }


def _metric(body):
    spec = METRICS.get(body.metric_id)
    if spec is None:
        raise PlanInvalid('metric_id ch∆∞a c√≥ trong registry.')
    year, month = body.period.year, body.period.month
    if type(year) is not int or type(month) is not int or not 1900 <= year <= 2100 or not 1 <= month <= 12:
        raise PlanInvalid('K·ª≥ metric c·∫ßn nƒÉm v√† th√°ng h·ª£p l·ªá.')
    units = body.units
    if not 1 <= len(units) <= 2 or len(set(units)) != len(units) or any(unit not in spec['units'] for unit in units):
        raise PlanInvalid('C·∫ßn m·ªôt ho·∫∑c hai m√£ nh√† m√°y ƒë√£ ƒëƒÉng k√Ω cho ch·ªâ ti√™u.')
    return {
        'metric_id': body.metric_id,
        'year': year,
        'month': month,
        'units': units,
        'include_notes': body.include_notes,
        'explanation_requested': body.explanation_requested,
    }


def _empty(value):
    return value in (None, '', [], {})


def normalize_payload(payload):
    """ƒê∆∞a JSON l·ªách nh·∫π c·ªßa model v·ªÅ ƒë√∫ng h·ª£p ƒë·ªìng tr∆∞·ªõc khi ki·ªÉm nghi√™m."""
    if not isinstance(payload, dict):
        return payload
    if 'sql' in payload:
        raise PlanInvalid('JSON c·ªßa planner ch·ª©a SQL t·ª± do.')
    data = {key: payload.get(key) for key in ('action', 'message', 'clarification', 'records', 'metric')}
    action = str(data.get('action') or '').strip().lower()
    data['action'] = action
    message = data.get('message') if isinstance(data.get('message'), str) else ''
    data['message'] = (message.strip() or 'C·∫ßn x√°c nh·∫≠n th√™m ƒë·ªÉ ƒë·ªçc s·ªë li·ªáu.')[:320]
    if _empty(data.get('clarification')):
        data['clarification'] = None
    if _empty(data.get('records')):
        data['records'] = None
    if _empty(data.get('metric')):
        data['metric'] = None
    if action in ('clarify', 'reject'):
        if action == 'clarify' and data['clarification'] is None and isinstance(payload.get('field'), str):
            data['clarification'] = {'field': payload['field'], 'reason': payload.get('reason') or 'missing'}
        if action == 'clarify' and isinstance(data['clarification'], dict) and 'reason' not in data['clarification']:
            data['clarification']['reason'] = 'missing'
        if action == 'reject':
            data['clarification'] = None
        data['records'] = None
        data['metric'] = None
    elif action == 'metric' and isinstance(data['metric'], dict):
        data['clarification'] = None
        data['records'] = None
        metric = data['metric']
        period = metric.get('period')
        if isinstance(period, dict):
            for part in ('year', 'month'):
                if isinstance(period.get(part), str) and period[part].isdigit():
                    period[part] = int(period[part])
        for flag in ('include_notes', 'explanation_requested'):
            value = metric.get(flag, False)
            metric[flag] = value.strip().lower() in ('1', 'true', 'yes') if isinstance(value, str) else bool(value)
    elif action == 'records' and isinstance(data['records'], dict):
        data['clarification'] = None
        data['metric'] = None
        records = data['records']
        if isinstance(records.get('filters'), dict):
            records['filters'] = [{'field': key, 'value': value} for key, value in records['filters'].items()]
    return data


def validate_plan(payload):
    if not isinstance(payload, dict):
        raise PlanInvalid('Planner ph·∫£i tr·∫£ m·ªôt ƒë·ªëi t∆∞·ª£ng JSON.')
    payload = normalize_payload(payload)
    try:
        plan = PlannerOutput.model_validate(payload)
    except ValidationError as exc:
        raise PlanInvalid('JSON c·ªßa planner kh√¥ng ƒë√∫ng schema.') from exc
    message = _message(plan.message)
    if plan.action in ('clarify', 'reject'):
        if plan.action == 'clarify':
            _check_exclusive(plan, 'clarification')
            if plan.clarification.field not in CLARIFY_FIELDS or plan.clarification.reason not in ('missing', 'ambiguous'):
                raise PlanIFILE0  ¬7‰g     8  p                XK  1        `           H      çÁÓïá›è5Ôïá›è5Ôïá›∂ò$Iâ›                    ±.          Ë	áà   0   x          Z     Xä    çÁÓïá›çÁÓïá›çÁÓïá›çÁÓïá›                        W O 5 C 8 5 ~ 1 . M A N       0   8             Xä    çÁÓïá›çÁÓïá›çÁÓïá›çÁÓïá›                        nw o w 6 4 _ m i c r o s o f t - w i n d o w s - i i s - a s p b i n a r i e s - w o w g c _ 3 1 b f 3 8 5 6 a d 3 6 4 e 3 5 _ 1 0 . 0 . 2 6 1 0 0 .  0 2 4 8 _ n o n e _ b 6 3 9 d a 3 1 9 e 6 9 b d a 5 . m a n i f e s t   Ä   ¯         Ÿ      DCMPA30Ä◊’ﬁ±ù '(˙≤öY3˙:hb06
™*Sµ
hf—"‚M(W/_6ŒÅ Ï¨(q;Ô¥ë(18—¸GfÉöı÷V•¸OßGâA]¶Ä)1®iE p?≈ttÄDˇ¡ı¬5!è!bC˝¢¡.˙àÏºp a(OFjGWö(gÉÉÅ©©is¶äÙÈ f¶,L	?∆èTêì	L}¯—Ë1
ˆVô/≈†A†
€&êmsÇÉÇ¡0          (               $ D S C        ˇˇˇˇÇyG