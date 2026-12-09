import logging
import os
import time
from datetime import datetime
from typing import Any, Dict, Tuple

import jwt
import requests

from .credentials import read_credential

logger = logging.getLogger()

# Transient GitHub failures worth retrying. The workflow_dispatch endpoint
# intermittently returns 500 "Failed to run workflow dispatch"; without a retry
# such a response was previously swallowed and the dispatch lost.
RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})
MAX_REQUEST_ATTEMPTS = 3
RETRY_BASE_DELAY_SECONDS = 1.0
MAX_RETRY_DELAY_SECONDS = 30.0
REQUEST_TIMEOUT_SECONDS = 10
TOKEN_REFRESH_MARGIN_SECONDS = 120

# Installation tokens carry only what the listener needs: dispatching workflows.
TOKEN_PERMISSIONS = {'actions': 'write'}


class GitHubClient:
    """Client for the GitHub API acting as the GitHub App installation.

    Every installation token is limited to one repository and to the actions:write permission.
    """

    _token_cache: Dict[str, Tuple[str, float]] = {}

    def __init__(self):
        self.app_id = os.environ.get('GITHUB_APP_ID')
        self.installation_id = os.environ.get('GITHUB_INSTALLATION_ID')
        self.base_url = "https://api.github.com"

    def _private_key(self) -> str:
        return read_credential('GITHUB_PRIVATE_KEY_ARN', 'GITHUB_PRIVATE_KEY_SSM_PARAMETER')

    def _create_jwt(self) -> str:
        now = int(time.time())
        payload = {
            'iat': now - 60,
            'exp': now + (9 * 60),
            'iss': self.app_id,
        }
        return jwt.encode(payload, self._private_key(), algorithm='RS256')

    def _get_installation_token(self, repository: str) -> str:
        """Return an installation token limited to <repository> (name without owner) and actions:write."""
        cached = self._token_cache.get(repository)
        if cached and cached[1] - time.time() > TOKEN_REFRESH_MARGIN_SECONDS:
            return cached[0]

        url = f"{self.base_url}/app/installations/{self.installation_id}/access_tokens"
        headers = {
            'Authorization': f'Bearer {self._create_jwt()}',
            'Accept': 'application/vnd.github+json',
        }
        body = {'repositories': [repository], 'permissions': TOKEN_PERMISSIONS}

        try:
            response = requests.post(url, headers=headers, json=body, timeout=REQUEST_TIMEOUT_SECONDS)
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to get an installation token for {repository}: {e}")
            raise

        data = response.json()
        token = data['token']
        expires_at = data.get('expires_at')
        expiry = (datetime.fromisoformat(expires_at.replace('Z', '+00:00')).timestamp()
                  if expires_at else time.time() + 3000)
        self._token_cache[repository] = (token, expiry)
        return token

    @staticmethod
    def _retry_delay(response, attempt: int) -> float:
        """Delay before the next retry: honor Retry-After up to a cap, else exponential backoff."""
        retry_after = response.headers.get('Retry-After')
        if retry_after:
            try:
                return min(float(retry_after), MAX_RETRY_DELAY_SECONDS)
            except (TypeError, ValueError):
                pass
        return RETRY_BASE_DELAY_SECONDS * (2 ** (attempt - 1))

    def make_request(self, method: str, endpoint: str, repository: str, **kwargs) -> Dict[str, Any]:
        """Make a request to the GitHub API with a token limited to <repository>.

        Transient failures (HTTP 429/5xx and connection/timeout errors) are retried
        with exponential backoff. Other 4xx errors raise immediately (no retry).
        """
        token = self._get_installation_token(repository)

        headers = kwargs.pop('headers', {})
        headers.update({
            'Authorization': f'token {token}',
            'Accept': 'application/vnd.github+json',
        })
        kwargs.setdefault('timeout', REQUEST_TIMEOUT_SECONDS)

        if not endpoint.startswith('/'):
            endpoint = f'/{endpoint}'
        url = f"{self.base_url}{endpoint}"

        for attempt in range(1, MAX_REQUEST_ATTEMPTS + 1):
            try:
                response = requests.request(method, url, headers=headers, **kwargs)

                if (response.status_code in RETRYABLE_STATUS_CODES
                        and attempt < MAX_REQUEST_ATTEMPTS):
                    delay = self._retry_delay(response, attempt)
                    logger.warning(
                        f"GitHub API {method} {endpoint} returned {response.status_code}; "
                        f"retry {attempt}/{MAX_REQUEST_ATTEMPTS - 1} in {delay:.1f}s"
                    )
                    time.sleep(delay)
                    continue

                response.raise_for_status()
                return response.json() if response.text else {}

            except (requests.exceptions.ConnectionError,
                    requests.exceptions.Timeout) as e:
                if attempt < MAX_REQUEST_ATTEMPTS:
                    delay = RETRY_BASE_DELAY_SECONDS * (2 ** (attempt - 1))
                    logger.warning(
                        f"GitHub API {method} {endpoint} connection error ({e}); "
                        f"retry {attempt}/{MAX_REQUEST_ATTEMPTS - 1} in {delay:.1f}s"
                    )
                    time.sleep(delay)
                    continue
                logger.error(f"GitHub API request failed: {e}")
                raise
            except requests.exceptions.RequestException as e:
                logger.error(f"GitHub API request failed: {e}")
                raise

        raise RuntimeError("make_request exhausted retries without returning")
