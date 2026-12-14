from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from uuid import uuid4


class HistoryStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as conn, conn:
            conn.executescript('''
                CREATE TABLE IF NOT EXISTS threads (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    revision INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS turns (
                    id TEXT PRIMARY KEY,
                    thread_id TEXT NOT NULL,
                    sequence INTEGER NOT NULL,
                    question TEXT NOT NULL,
                    context_mode TEXT NOT NULL,
                    status TEXT NOT NULL,
                    response_json TEXT NOT NULL,
                    context_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE (thread_id, sequence)
                );
            ''')

    def _connect(self):
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def create_thread(self, title='Đoạn chat mới'):
        now = _now()
        thread_id = str(uuid4())
        with closing(self._connect()) as conn, conn:
            conn.execute(
                'INSERT INTO threads (id, title, revision, created_at, updated_at) VALUES (?, ?, 0, ?, ?)',
                (thread_id, title, now, now),
            )
        return {'id': thread_id, 'title': title, 'revision': 0, 'created_at': now, 'updated_at': now}

    def get_thread(self, thread_id):
        with closing(self._connect()) as conn, conn:
            row = conn.execute('SELECT * FROM threads WHERE id = ?', (thread_id,)).fetchone()
        return dict(row) if row else None

    def context(self, thread_id):
        with closing(self._connect()) as conn, conn:
            rows = conn.execute(
                '''SELECT context_json FROM turns
                   WHERE thread_id = ? AND status IN ('ok', 'no_data', 'clarify')
                   ORDER BY sequence DESC LIMIT 4''',
                (thread_id,),
            ).fetchall()
        items = []
        for row in reversed(rows):
            payload = json.loads(row['context_json'])
            if payload:
                items.append(payload)
        return items

    def add_turn(self, thread_id, question, context_mode, status, response, context):
        now = _now()
        turn_id = str(uuid4())
        with closing(self._connect()) as conn, conn:
            thread = conn.execute('SELECT revision, title FROM threads WHERE id = ?', (thread_id,)).fetchone()
            if thread is None:
                return None
            sequence = conn.execute('SELECT COALESCE(MAX(sequence), 0) + 1 FROM turns WHERE thread_id = ?', (thread_id,)).fetchone()[0]
            revision = thread['revision'] + 1
            conn.execute(
                '''INSERT INTO turns
                   (id, thread_id, sequence, question, context_mode, status, response_json, context_json, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                (turn_id, thread_id, sequence, question, context_mode, status,
                 json.dumps(response, ensure_ascii=False), json.dumps(context, ensure_ascii=False), now),
            )
            title = question[:80] if thread['title'] == 'Đoạn chat mới' else thread['title']
            conn.execute('UPDATE threads SET revision = ?, title = ?, updated_at = ? WHERE id = ?', (revision, title, now, thread_id))
        return {'id': turn_id, 'sequence': sequence, 'revision': revision}

    def turns(self, thread_id):
        with closing(self._connect()) as conn, conn:
            thread = conn.execute('SELECT revision FROM threads WHERE id = ?', (thread_id,)).fetchone()
            if thread is None:
                return None
            rows = conn.execute(
                '''SELECT id, sequence, question, context_mode, status, response_json, created_at
                   FROM turns WHERE thread_id = ? ORDER BY sequence''',
                (thread_id,),
            ).fetchall()
        items = []
        for row in rows:
            body = json.loads(row['response_json'])
            items.append({
                'turn_id': row['id'],
                'sequence': row['sequence'],
                'question': row['question'],
                'context_mode': row['context_mode'],
                'status': row['status'],
                'created_at': row['created_at'],
                'response': body,
            })
        return {'revision': thread['revision'], 'items': items}


def _now():
    return datetime.now(timezone.utc).isoformat()
