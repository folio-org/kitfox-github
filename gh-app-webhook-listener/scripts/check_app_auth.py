#!/usr/bin/env python3
"""Manual check of the GitHub App credentials: mints an installation token limited to one repository and reads it.

Environment:
    GITHUB_APP_ID             GitHub App ID
    GITHUB_INSTALLATION_ID    installation ID
    GITHUB_PRIVATE_KEY_PATH   path to the App private key (PEM)
    GITHUB_REPOSITORY         repository to read, default folio-org/kitfox-github
"""
import os
import sys
import time
from pathlib import Path

import jwt
import requests

TIMEOUT = 10


def main() -> int:
    app_id = os.environ['GITHUB_APP_ID']
    installation_id = os.environ['GITHUB_INSTALLATION_ID']
    key = Path(os.path.expanduser(os.environ['GITHUB_PRIVATE_KEY_PATH'])).read_text(encoding='utf-8')
    owner, repo = os.environ.get('GITHUB_REPOSITORY', 'folio-org/kitfox-github').split('/', 1)

    now = int(time.time())
    app_jwt = jwt.encode({'iat': now - 60, 'exp': now + 9 * 60, 'iss': app_id}, key, algorithm='RS256')

    response = requests.post(
        f'https://api.github.com/app/installations/{installation_id}/access_tokens',
        headers={'Authorization': f'Bearer {app_jwt}', 'Accept': 'application/vnd.github+json'},
        json={'repositories': [repo], 'permissions': {'metadata': 'read'}},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    token = response.json()['token']

    repo_info = requests.get(
        f'https://api.github.com/repos/{owner}/{repo}',
        headers={'Authorization': f'token {token}', 'Accept': 'application/vnd.github+json'},
        timeout=TIMEOUT,
    )
    repo_info.raise_for_status()
    print(f"OK: installation {installation_id} can read {repo_info.json()['full_name']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
