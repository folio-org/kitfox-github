import json
import os
import tempfile
import time
import unittest
from unittest import mock

import helpers

from check_processor import handler as processor
from common import github_client as github_client_module
from common.github_client import GitHubClient, TOKEN_PERMISSIONS
from common.workflow_trigger import DispatchNotAllowed, WorkflowTrigger

ALLOWED = 'folio-org/kitfox-github,folio-org/platform-lsp'


def sqs_record(event_type: str, payload: dict, action: str = '') -> dict:
    return {'body': json.dumps({
        'event_type': event_type,
        'action': action,
        'delivery_id': 'delivery-1',
        'payload': payload,
    })}


def pull_request_closed(repo: str = 'app-acquisitions') -> dict:
    return {
        'action': 'closed',
        'repository': {'name': repo, 'owner': {'login': 'folio-org'}},
        'pull_request': {
            'id': 1, 'number': 97, 'merged': True,
            'head': {'ref': 'version-update/R1-2026', 'sha': 'b' * 40},
            'base': {'ref': 'R1-2026', 'sha': 'c' * 40},
        },
    }


class ConfigLoadingTest(unittest.TestCase):

    def test_local_config_is_loaded(self):
        with mock.patch.dict(os.environ, {'LOCAL_CONFIG_PATH': str(helpers.CONFIG_FILE)}):
            config = processor.load_config()
        self.assertTrue(config['event_mappings'])

    def test_missing_bucket_raises(self):
        with mock.patch.dict(os.environ, {'LOCAL_CONFIG_PATH': '', 'CONFIG_BUCKET_NAME': ''}):
            with self.assertRaises(RuntimeError):
                processor.load_config()

    def test_config_without_mappings_raises(self):
        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
            json.dump({'event_mappings': []}, f)
        self.addCleanup(os.unlink, f.name)
        with mock.patch.dict(os.environ, {'LOCAL_CONFIG_PATH': f.name}):
            with self.assertRaises(RuntimeError):
                processor.load_config()

    def test_handler_fails_the_invocation_when_config_cannot_be_loaded(self):
        with mock.patch.object(processor, 'load_config', side_effect=RuntimeError('no config')):
            with self.assertRaises(RuntimeError):
                processor.handler({'Records': [sqs_record('push', {})]}, None)


class WorkflowTriggerTest(unittest.TestCase):

    def setUp(self):
        self.client = mock.MagicMock()
        self.trigger = WorkflowTrigger(self.client, ALLOWED.split(','))

    def test_allowlisted_repository_is_dispatched_with_a_repository_scoped_token(self):
        self.trigger.trigger_workflow('folio-org', 'kitfox-github', 'post-merge-flow.yml', 'master', {'a': '1'})

        kwargs = self.client.make_request.call_args.kwargs
        self.assertEqual(kwargs['repository'], 'kitfox-github')
        self.assertEqual(kwargs['endpoint'], 'repos/folio-org/kitfox-github/actions/workflows/post-merge-flow.yml/dispatches')
        self.assertEqual(kwargs['json'], {'ref': 'master', 'inputs': {'a': '1'}})

    def test_repository_outside_the_allowlist_is_refused(self):
        with self.assertRaises(DispatchNotAllowed):
            self.trigger.trigger_workflow('folio-org', 'app-acquisitions', 'update-scheduler.yml')
        with self.assertRaises(DispatchNotAllowed):
            self.trigger.trigger_workflow('someone-else', 'kitfox-github', 'pr-check.yml')
        self.client.make_request.assert_not_called()

    def test_invalid_workflow_file_is_refused(self):
        with self.assertRaises(DispatchNotAllowed):
            self.trigger.trigger_workflow('folio-org', 'kitfox-github', '../../evil')
        self.client.make_request.assert_not_called()

    def test_wildcard_allowlist_matches_concrete_repositories_only(self):
        trigger = WorkflowTrigger(self.client, ['EBSCOIS/app-*'])
        self.assertTrue(trigger.is_allowed('EBSCOIS', 'app-panorama'))
        self.assertFalse(trigger.is_allowed('EBSCOIS', 'mod-panorama'))
        self.assertFalse(trigger.is_allowed('EBSCOIS', 'app-*'))

    def test_empty_allowlist_refuses_everything(self):
        trigger = WorkflowTrigger(self.client, [])
        with self.assertRaises(DispatchNotAllowed):
            trigger.trigger_workflow('folio-org', 'kitfox-github', 'pr-check.yml')


class GitHubClientTest(unittest.TestCase):

    def setUp(self):
        GitHubClient._token_cache.clear()
        env = {'GITHUB_APP_ID': '1', 'GITHUB_INSTALLATION_ID': '77783003'}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        jwt_patch = mock.patch.object(GitHubClient, '_create_jwt', return_value='jwt')
        jwt_patch.start()
        self.addCleanup(jwt_patch.stop)

    def token_response(self, token: str = 'tkn'):
        response = mock.MagicMock()
        expires = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.time() + 3600))
        response.json.return_value = {'token': token, 'expires_at': expires}
        return response

    def test_installation_token_is_limited_to_the_repository_and_actions_write(self):
        with mock.patch.object(github_client_module.requests, 'post', return_value=self.token_response()) as post:
            token = GitHubClient()._get_installation_token('kitfox-github')

        self.assertEqual(token, 'tkn')
        kwargs = post.call_args.kwargs
        self.assertEqual(kwargs['json'], {'repositories': ['kitfox-github'], 'permissions': TOKEN_PERMISSIONS})
        self.assertEqual(TOKEN_PERMISSIONS, {'actions': 'write'})
        self.assertIn('timeout', kwargs)

    def test_installation_token_is_cached_per_repository(self):
        with mock.patch.object(github_client_module.requests, 'post', return_value=self.token_response()) as post:
            client = GitHubClient()
            client._get_installation_token('kitfox-github')
            client._get_installation_token('kitfox-github')
            client._get_installation_token('platform-lsp')

        self.assertEqual(post.call_count, 2)

    def test_requests_have_a_timeout_and_capped_retry_after(self):
        retry = mock.MagicMock(status_code=503, headers={'Retry-After': '3600'})
        ok = mock.MagicMock(status_code=204, text='')
        with mock.patch.object(github_client_module.requests, 'post', return_value=self.token_response()), \
                mock.patch.object(github_client_module.requests, 'request', side_effect=[retry, ok]) as request, \
                mock.patch.object(github_client_module.time, 'sleep') as sleep:
            GitHubClient().make_request('POST', 'repos/folio-org/kitfox-github/x', repository='kitfox-github')

        self.assertIn('timeout', request.call_args.kwargs)
        sleep.assert_called_once_with(github_client_module.MAX_RETRY_DELAY_SECONDS)


class ProcessorHandlerTest(unittest.TestCase):

    def setUp(self):
        env = {'LOCAL_CONFIG_PATH': str(helpers.CONFIG_FILE), 'DISPATCH_ALLOWED_REPOSITORIES': ALLOWED}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)

        self.client = mock.MagicMock()
        client_patch = mock.patch.object(processor, 'GitHubClient', return_value=self.client)
        client_patch.start()
        self.addCleanup(client_patch.stop)

    def test_merged_pull_request_is_dispatched_to_kitfox_github(self):
        processor.handler({'Records': [sqs_record('pull_request', pull_request_closed(), 'closed')]}, None)

        kwargs = self.client.make_request.call_args.kwargs
        self.assertEqual(kwargs['repository'], 'kitfox-github')
        self.assertIn('/actions/workflows/', kwargs['endpoint'])
        self.assertEqual(kwargs['json']['inputs']['pr_number'], '97')

    def test_check_suite_without_pull_request_is_skipped(self):
        payload = {
            'repository': {'name': 'app-acquisitions', 'owner': {'login': 'folio-org'}},
            'check_suite': {'id': 5, 'head_branch': 'x', 'head_sha': 'd' * 40, 'pull_requests': []},
        }
        processor.handler({'Records': [sqs_record('check_suite', payload, 'requested')]}, None)
        self.client.make_request.assert_not_called()

    def test_dispatch_outside_the_allowlist_fails_the_record(self):
        with mock.patch.dict(os.environ, {'DISPATCH_ALLOWED_REPOSITORIES': 'folio-org/platform-lsp'}):
            with self.assertRaises(RuntimeError):
                processor.handler({'Records': [sqs_record('pull_request', pull_request_closed(), 'closed')]}, None)
        self.client.make_request.assert_not_called()


if __name__ == '__main__':
    unittest.main()
