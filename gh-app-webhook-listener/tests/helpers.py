import sys
import types
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parent.parent / 'src'
CONFIG_FILE = Path(__file__).resolve().parent.parent / 'terraform' / 'environments' / 'github_events_config.json'

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

try:
    import boto3  # noqa: F401
except ImportError:
    stub = types.ModuleType('boto3')
    stub.client = mock.MagicMock(name='boto3.client')
    sys.modules['boto3'] = stub
