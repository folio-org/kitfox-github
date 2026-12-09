import base64
import binascii
import hashlib
import hmac
import json
import logging
import os
from typing import Any, Dict, Optional

import boto3

logger = logging.getLogger()
logger.setLevel(os.environ.get('LOG_LEVEL', 'INFO'))

ALLOWED_EVENTS = frozenset({
    'pull_request',
    'push',
    'check_suite',
    'check_run',
    'merge_group',
    'workflow_run',
})

# The whole payload is forwarded to SQS, whose message limit is 256 KB.
MAX_BODY_BYTES = 240 * 1024

_webhook_secret: Optional[str] = None
_sqs_client = None


def _response(status_code: int, body: Dict[str, Any]) -> Dict[str, Any]:
    return {'statusCode': status_code, 'body': json.dumps(body)}


def get_webhook_secret() -> str:
    """Return the webhook secret from SSM Parameter Store or Secrets Manager, cached per Lambda instance."""
    global _webhook_secret
    if _webhook_secret is None:
        parameter = os.environ.get('WEBHOOK_SECRET_SSM_PARAMETER')
        if parameter:
            response = boto3.client('ssm').get_parameter(Name=parameter, WithDecryption=True)
            _webhook_secret = response['Parameter']['Value']
        else:
            response = boto3.client('secretsmanager').get_secret_value(SecretId=os.environ['WEBHOOK_SECRET_ARN'])
            _webhook_secret = response['SecretString']
    return _webhook_secret


def _sqs():
    global _sqs_client
    if _sqs_client is None:
        _sqs_client = boto3.client('sqs')
    return _sqs_client


def generate_signature(payload: bytes, secret: str) -> str:
    """Return the GitHub signature of the payload in the sha256=<hex> format."""
    digest = hmac.new(secret.encode('utf-8'), payload, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def validate_github_signature(payload: bytes, signature: str, secret: str) -> bool:
    """Check the X-Hub-Signature-256 header against the raw request body."""
    if not signature or not secret or not signature.startswith('sha256='):
        return False
    return hmac.compare_digest(generate_signature(payload, secret), signature)


def _raw_body(event: Dict[str, Any]) -> bytes:
    body = event.get('body') or ''
    if event.get('isBase64Encoded'):
        return base64.b64decode(body, validate=True)
    return body.encode('utf-8')


def _owner_login(payload: Dict[str, Any]) -> str:
    repository = payload.get('repository') or {}
    owner = (repository.get('owner') or {}).get('login')
    if not owner:
        owner = (payload.get('organization') or {}).get('login', '')
    return owner or ''


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Validate a GitHub webhook delivery and queue it for the check processor."""
    headers = {k.lower(): v for k, v in (event.get('headers') or {}).items()}
    github_event = headers.get('x-github-event', '')
    delivery_id = headers.get('x-github-delivery', '')

    try:
        try:
            body = _raw_body(event)
        except (binascii.Error, ValueError):
            logger.warning("Delivery %s: body is not valid base64", delivery_id)
            return _response(400, {'error': 'Invalid body'})

        if len(body) > MAX_BODY_BYTES:
            logger.warning("Delivery %s (%s): body of %d bytes exceeds %d", delivery_id, github_event, len(body),
                           MAX_BODY_BYTES)
            return _response(413, {'error': 'Payload too large'})

        signature = headers.get('x-hub-signature-256', '')
        if not validate_github_signature(body, signature, get_webhook_secret()):
            logger.warning("Delivery %s (%s): missing or invalid signature", delivery_id, github_event)
            return _response(401, {'error': 'Invalid signature'})

        if github_event == 'ping':
            return _response(200, {'message': 'pong'})

        if github_event not in ALLOWED_EVENTS:
            logger.info("Delivery %s: event %s is not processed", delivery_id, github_event)
            return _response(200, {'message': 'Event ignored'})

        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            logger.warning("Delivery %s (%s): body is not valid JSON", delivery_id, github_event)
            return _response(400, {'error': 'Invalid JSON payload'})
        if not isinstance(payload, dict):
            return _response(400, {'error': 'Invalid JSON payload'})

        expected_installation = os.environ.get('GITHUB_INSTALLATION_ID', '')
        installation = str((payload.get('installation') or {}).get('id', ''))
        if expected_installation and installation != expected_installation:
            logger.warning("Delivery %s (%s): unexpected installation %r", delivery_id, github_event, installation)
            return _response(403, {'error': 'Unexpected installation'})

        allowed_org = os.environ.get('ALLOWED_ORG', '')
        owner = _owner_login(payload)
        if allowed_org and owner.lower() != allowed_org.lower():
            logger.warning("Delivery %s (%s): unexpected owner %r", delivery_id, github_event, owner)
            return _response(403, {'error': 'Unexpected owner'})

        action = payload.get('action', '') or ''
        repository = (payload.get('repository') or {}).get('full_name', '')

        message_attributes = {
            'event_type': {'DataType': 'String', 'StringValue': github_event},
            'delivery_id': {'DataType': 'String', 'StringValue': delivery_id or 'unknown'},
        }
        if action:
            message_attributes['action'] = {'DataType': 'String', 'StringValue': action}

        _sqs().send_message(
            QueueUrl=os.environ['SQS_QUEUE_URL'],
            MessageBody=json.dumps({
                'event_type': github_event,
                'action': action,
                'delivery_id': delivery_id,
                'payload': payload,
            }),
            MessageAttributes=message_attributes,
        )

        logger.info("Queued delivery %s: %s/%s for %s", delivery_id, github_event, action, repository)
        return _response(200, {'message': 'Webhook received', 'delivery_id': delivery_id})

    except Exception:
        logger.exception("Delivery %s (%s): unexpected error", delivery_id, github_event)
        return _response(500, {'error': 'Internal server error'})
