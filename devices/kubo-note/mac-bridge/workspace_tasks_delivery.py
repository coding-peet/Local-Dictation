"""Opt-in recorder delivery to one explicitly bound Google Tasks MCP list."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
import sqlite3
import sys

from pala_google import DestinationUnavailable
from workspace_tasks_mcp import GoogleTasksMcp, MCP_URL, McpReadError, _string


TASKS_WRITE = 'https://www.googleapis.com/auth/tasks'


class RecorderTasksMcp(GoogleTasksMcp):
    def create_task(self, list_id, title, text):
        task = self._call_tool(MCP_URL, 'create_task', {
            'taskListId': list_id, 'title': title, 'description': text,
        })
        return _string(task, 'id', required=True)

    def get_task(self, task_id):
        return self._call_tool(MCP_URL, 'get_task', {'taskId': task_id})


@contextmanager
def connected_tasks(state, binding):
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2.credentials import Credentials
    import json

    try:
        grant = json.loads((state / 'workspace-write-token.json').read_text(encoding='utf-8'))
        if set(grant.get('scopes', ())) != {TASKS_WRITE} or not grant.get('refresh_token'):
            raise ValueError('An exact renewable Tasks grant is required.')
        credentials = Credentials.from_authorized_user_info(grant, [TASKS_WRITE])
        with AuthorizedSession(credentials, max_refresh_attempts=0) as session:
            client = RecorderTasksMcp(session)
            lists = list(client._lists())
            if (lists.count((binding['account_list_id'], binding['account_list_title'])) != 1
                    or lists.count((binding['list_id'], binding['title'])) != 1
                    or sum(title == binding['title'] for _, title in lists) != 1):
                raise McpReadError('The authenticated account or selected Tasks list changed.')
            yield client
    except (OSError, ValueError, RuntimeError) as error:
        raise DestinationUnavailable('The configured Workspace Tasks connection is unavailable.') from error


@dataclass(frozen=True)
class WorkspaceDelivery:
    digest: str
    plan: str | None
    list_id: str
    title: str
    text: str
    state: object
    client: object

    def settle(self, mode):
        if mode not in ('write', 'reconcile'):
            raise ValueError('Invalid recorder delivery mode.')
        try:
            with closing(sqlite3.connect(self.state / 'workspace-task-receipts.sqlite')) as db:
                with db:
                    db.execute('''CREATE TABLE IF NOT EXISTS delivery (
                        digest TEXT PRIMARY KEY, remote_id TEXT, confirmed INTEGER NOT NULL DEFAULT 0
                    )''')
                    row = db.execute('SELECT remote_id FROM delivery WHERE digest=?', (self.digest,)).fetchone()
                    if row is None and mode == 'write':
                        admitted = db.execute('INSERT OR IGNORE INTO delivery(digest) VALUES (?)',
                                              (self.digest,)).rowcount == 1
                    else:
                        admitted = False
                if admitted:
                    remote_id = self.client.create_task(self.list_id, self.title, self.text)
                    with db:
                        db.execute('UPDATE delivery SET remote_id=? WHERE digest=?', (remote_id, self.digest))
                else:
                    remote_id = row[0] if row else None
                if not remote_id:
                    return False
                saved = self.client.get_task(remote_id)
                if (saved.get('id') != remote_id or saved.get('taskListId') != self.list_id
                        or saved.get('title') != self.title or saved.get('description') != self.text
                        or saved.get('deleted')):
                    return False
                with db:
                    db.execute('UPDATE delivery SET confirmed=1 WHERE digest=?', (self.digest,))
                return True
        except Exception as error:
            print(f'Workspace Tasks delivery pending ({type(error).__name__}).', file=sys.stderr, flush=True)
            return False


def workspace_accepts_recording(binding, device, note):
    fields = ('note_id', 'list_id', 'title', 'account_list_id', 'account_list_title')
    return (isinstance(binding, dict)
            and all(isinstance(binding.get(field), str) and binding[field].strip() for field in fields)
            and binding['list_id'] not in ('~default', '@default', binding['account_list_id'])
            and type(note) is int and type(binding.get('first_note')) is int
            and 0 < binding['first_note'] <= note <= 2147483647 and binding['note_id'] == device)


@contextmanager
def prepare_workspace_delivery(state, binding, device, note, captured, text, plan, digest):
    if not workspace_accepts_recording(binding, device, note):
        raise DestinationUnavailable('This recording is outside the selected Workspace Tasks route.')
    if len(text.encode('utf-16-le')) // 2 > 8192:
        raise DestinationUnavailable('The complete transcript exceeds the Workspace Tasks description limit.')
    if plan not in (None, '', 'V2', 'LEGACY'):
        raise DestinationUnavailable('The recording already has a different delivery plan.')
    selected_plan = 'V2' if plan in ('', 'V2') else None
    title = ' '.join(text.split())[:89].rstrip()
    if not title:
        raise DestinationUnavailable('The transcript has no title text.')
    # Include the provider and account binding in the device-owned claim.
    claim = digest(device, note, captured, text, binding['account_list_id'], binding['list_id'],
                   'workspace-tasks', selected_plan, [title])
    with connected_tasks(state, binding) as client:
        yield WorkspaceDelivery(claim, selected_plan, binding['list_id'], title, text, state, client)
