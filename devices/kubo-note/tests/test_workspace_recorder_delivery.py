from contextlib import contextmanager
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path

from bridge import Bridge
from recorder_delivery import prepare_delivery

DEVICE = '70041dd816a8'
RECORDING = 1073806000
TARGET = {'note_id': DEVICE, 'first_note': RECORDING, 'list_id': 'dev-list',
          'title': 'Kubo Note Stage 3', 'account_list_id': 'account-list', 'account_list_title': 'Ideas'}
TEXT = 'This is the complete first and second part of a single dev recording.'
CAPTURED = '2026-11-28T22:00:00Z'


class FakeTasks:
    def __init__(self):
        self.creates = []
        self.tasks = {}
        self.fail_after_write = False
        self.hide = False

    def create_task(self, list_id, title, text):
        self.creates.append((list_id, title, text))
        task = {'id': 'remote-task', 'taskListId': list_id, 'title': title, 'description': text}
        self.tasks[task['id']] = task
        if self.fail_after_write:
            raise TimeoutError()
        return task['id']

    def get_task(self, task_id):
        return {} if self.hide else self.tasks[task_id]


class WorkspaceRecorderDeliveryTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.state = Path(directory)
        self.client = FakeTasks()
        self.config = {'processing_mode': 'kubo', 'workspace_tasks_delivery': TARGET.copy()}
        self.bridge = Bridge(self.state, self.config)
        self.enterContext(patch('workspace_tasks_delivery.connected_tasks', self.connected))
        self.enterContext(patch('recorder_delivery._api', side_effect=AssertionError('REST was used')))

    @contextmanager
    def connected(self, state, provision):
        assert state == self.state and provision == TARGET
        yield self.client

    def plan(self, device=DEVICE, note=RECORDING):
        return self.bridge.dispatch('/pala/recorder-plan',
            payload(note, plan=''), 'application/json', device=device)

    def apply(self, plan, mode='write'):
        return self.bridge.dispatch('/pala/recorder-apply',
            payload(RECORDING, **plan, mode=mode), 'application/json', device=DEVICE)

    def test_normal_bridge_plan_apply_and_reconcile_write_one_complete_transcript(self):
        plan = self.plan()
        self.assertEqual(plan['plan'], 'V2')
        self.assertEqual(self.client.creates, [])
        self.assertTrue(self.apply(plan)['confirmed'])
        self.assertTrue(self.apply(plan)['confirmed'])
        self.assertTrue(self.apply(plan, 'reconcile')['confirmed'])
        self.assertEqual(len(self.client.creates), 1)
        self.assertEqual(self.client.creates[0][::2], ('dev-list', TEXT))

    def test_lost_reply_never_authorizes_another_create(self):
        plan = self.plan()
        self.client.fail_after_write = True
        self.assertFalse(self.apply(plan)['confirmed'])
        self.assertFalse(self.apply(plan, 'reconcile')['confirmed'])
        self.assertFalse(self.apply(plan)['confirmed'])
        self.assertEqual(len(self.client.creates), 1)

    def test_known_remote_id_is_reconciled_after_readback_recovers(self):
        plan = self.plan()
        self.client.hide = True
        self.assertFalse(self.apply(plan)['confirmed'])
        self.client.hide = False
        self.assertTrue(self.apply(plan, 'reconcile')['confirmed'])
        self.assertEqual(len(self.client.creates), 1)

    def test_previous_recording_and_other_note_are_held(self):
        self.assertEqual(self.plan(note=RECORDING-1), {'confirmed':False})
        self.assertEqual(self.plan(device='70041dd7b128'), {'confirmed':False})
        self.assertEqual(self.client.creates, [])

def payload(note, **fields):
    import json
    return json.dumps({'note': note, 'captured': CAPTURED, 'text': TEXT, **fields}).encode()
