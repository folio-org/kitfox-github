import os
from typing import Dict

import boto3

_cache: Dict[str, str] = {}


def read_credential(arn_env: str, ssm_env: str) -> str:
    """Return a credential from SSM Parameter Store if <ssm_env> is set, else from Secrets Manager (<arn_env>).

    The value is cached for the lifetime of the Lambda instance.
    """
    parameter = os.environ.get(ssm_env)
    cache_key = f"ssm:{parameter}" if parameter else f"sm:{os.environ[arn_env]}"
    if cache_key not in _cache:
        if parameter:
            value = boto3.client('ssm').get_parameter(Name=parameter, WithDecryption=True)['Parameter']['Value']
        else:
            value = boto3.client('secretsmanager').get_secret_value(SecretId=os.environ[arn_env])['SecretString']
        _cache[cache_key] = value
    return _cache[cache_key]
