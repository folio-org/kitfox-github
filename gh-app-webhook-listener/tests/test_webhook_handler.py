import base64
import hashlib
import hmac
import json
import logging
import os
import unittest
from unittest import mock

import helpers  # noqa: F401

from webhook_handler import handler as webhook

SECRET = 'test-webhook-secret'
INSTALLATION_ID = '77783003'


def sign(body: bytes, secret: str = SECRET) -> str:
    return 'sha256=' + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def push_payload(owner: str = 'folio-org', installation: str = INSTALLATION_ID) -> dict:
    return {
        'ref': 'refs/heads/snapshot',
        'after': 'a' * 40,
        'installation': {'id': int(installation)},
        'repository': {'full_name': f'{owner}/app-acquisitions', 'name': 'app-acquisitions', 'owner': {'login': owner}},
        'commits': [{'added': [], 'modified': ['application.lock.json'], 'removed': []}],
    }


def api_event(body: bytes, event_type: str = 'push', signature=None, base64_encoded: bool = False) -> dict:
    return {
        'headers': {
            'X-GitHub-Event': event_type,
            'X-GitHub-Delivery': 'delivery-1',
            'X-Hub-Signature-256': sign(body) if signature is None else signature,
        },
        'body': base64.b64encode(body).decode() if base64_encoded else body.decode(),
        'isBase64Encoded': base64_encoded,
    }


class WebhookHandlerTest(unittest.TestCase):

    def setUp(self):
        env = {
            'SQS_QUEUE_URL': 'https://sqs.example/queue',
            'GITHUB_INSTALLATION_ID': INSTALLATION_ID,
            'ALLOWED_ORG': 'folio-org',
        }
        patcher = mock.patch.dict(os.environ, env, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)

        secret = mock.patch.object(webhook, 'get_webhook_secret', return_value=SECRET)
        secret.start()
        self.addCleanup(secret.stop)

        self.sqs = mock.MagicMock()
        sqs = mock.patch.object(webhook, '_sqs', return_value=self.sqs)
        sqs.start()
        self.addCleanup(sqs.stop)

    def test_valid_delivery_is_queued(self):
        body = json.dumps(push_payload()).encode()
        response = webhook.handler(api_event(body), None)

        self.assertEqual(response['statusCode'], 200)
        self.sqs.send_message.assert_called_once()
        message = json.loads(self.sqs.send_message.call_args.kwargs['MessageBody'])
        self.assertEqual(message['event_type'], 'push')
        self.assertEqual(message['delivery_id'], 'delivery-1')
        self.assertEqual(message['payload']['repository']['name'], 'app-acquisitions')

    def test_base64_body_is_decoded_before_the_signature_check(self):
        body = json.dumps(push_payload()).encode()
        response = webhook.handler(api_event(body, base64_encoded=True), None)

        self.assertEqual(response['statusCode'], 200)
        self.sqs.send_message.assert_called_once()

    def test_invalid_base64_body_is_rejected(self):
        event = api_event(b'{}')
        event['isBase64Encoded'] = True
        event['body'] = '***'

        self.assertEqual(webhook.handler(event, None)['statusCode'], 400)
        self.sqs.send_message.assert_not_called()

    def test_invalid_signature_is_rejected(self):
        body = json.dumps(push_payload()).encode()
        response = webhook.handler(api_event(body, signature=sign(body, 'other-secret')), None)

        self.assertEqual(response['statusCode'], 401)
        self.sqs.send_message.assert_not_called()

    def test_missing_signature_is_rejected(self):
        body = json.dumps(push_payload()).encode()
        response = webhook.handler(api_event(body, signature=''), None)

        self.assertEqual(response['statusCode'], 401)
        self.sqs.send_message.assert_not_called()

    def test_oversized_body_is_rejected(self):
        body = b'{"x": "' + b'a' * webhook.MAX_BODY_BYTES + b'"}'
        response = webhook.handler(api_event(body), None)

        self.assertEqual(response['statusCode'], 413)
        self.sqs.send_message.assert_not_called()

    def test_ping_is_answered_without_queueing(self):
        body = json.dumps({'zen': 'Keep it logically awesome.'}).encode()
        response = webhook.handler(api_event(body, event_type='ping'), None)

        self.assertEqual(response['statusCode'], 200)
        self.sqs.send_message.assert_not_called()

    def test_unrouted_event_is_ignored(self):
        body = json.dumps(push_payload()).encode()
        response = webhook.handler(api_event(body, event_type='issues'), None)

        self.assertEqual(response['statusCode'], 200)
        self.sqs.send_message.assert_not_called()

    def test_foreign_installation_is_rejected(self):
        body = json.dumps(push_payload(installation='1')).encode()
        response = webhook.handler(api_event(body), None)

        self.assertEqual(response['statusCode'], 403)
        self.sqs.send_message.assert_not_called()

    def test_foreign_owner_is_rejected(self):
        body = json.dumps(push_payload(owner='someone-else')).encode()
        response = webhook.handler(api_event(body), None)

        self.assertEqual(response['statusCode'], 403)
        self.sqs.send_message.assert_not_called()

    def test_body_and_signature_are_not_logged(self):
        payload = push_payload()
        payload['marker'] = 'body-marker-value'
        body = json.dumps(payload).encode()
        event = api_event(body)

        with self.assertLogs(level=logging.DEBUG) as logs:
            logging.getLogger().debug('start')
            webhook.handler(event, None)

        output = '\n'.join(logs.output)
        self.assertNotIn('body-marker-value', output)
        self.assertNotIn(event['headers']['X-Hub-Signature-256'], output)

    def test_signature_helpers(self):
        body = b'{"a": 1}'
        self.assertTrue(webhook.validate_github_signature(body, sign(body), SECRET))
        self.assertFalse(webhook.validate_github_signature(body, sign(body)[7:], SECRET))
        self.assertFalse(webhook.validate_github_signature(body, sign(body), ''))


if __name__ == '__main__':
    unittest.main()
