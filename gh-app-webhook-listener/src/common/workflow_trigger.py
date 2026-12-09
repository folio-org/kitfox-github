import fnmatch
import json
import logging
import re
from typing import Any, Dict, Iterable, Optional

from .github_client import GitHubClient

logger = logging.getLogger()
logger.setLevel(logging.INFO)

WORKFLOW_FILE_PATTERN = re.compile(r'^[A-Za-z0-9._-]+\.ya?ml$')


class DispatchNotAllowed(Exception):
    """The dispatch target is not in the allowlist or the workflow name is invalid."""


class WorkflowTrigger:
    """Dispatches GitHub Actions workflows, only in allowlisted repositories."""

    def __init__(self, github_client: GitHubClient, allowed_repositories: Iterable[str]):
        """
        Args:
            github_client: GitHub client acting as the App installation
            allowed_repositories: owner/name of the repositories where dispatching is allowed; wildcards allowed
        """
        self.github_client = github_client
        self.allowed_repositories = tuple(r.strip().lower() for r in allowed_repositories if r.strip())

    def is_allowed(self, owner: str, repo: str) -> bool:
        target = f"{owner}/{repo}".lower()
        if '*' in target or '?' in target or '[' in target:
            return False
        return any(fnmatch.fnmatchcase(target, pattern) for pattern in self.allowed_repositories)

    def trigger_workflow(self, owner: str, repo: str, workflow_file: str,
                         ref: str = "main", inputs: Optional[Dict[str, Any]] = None) -> bool:
        """
        Dispatch a workflow with workflow_dispatch.

        Raises:
            DispatchNotAllowed: the repository is not allowlisted or the workflow name is invalid.
            Exception: any API failure is re-raised so the SQS message is retried and dead-lettered
                instead of the dispatch being silently dropped.
        """
        if not self.is_allowed(owner, repo):
            raise DispatchNotAllowed(f"Dispatch to {owner}/{repo} is not allowed")

        workflow_id = workflow_file.lstrip('/').split('/')[-1]
        if not WORKFLOW_FILE_PATTERN.match(workflow_id):
            raise DispatchNotAllowed(f"Invalid workflow file name: {workflow_file!r}")

        payload: Dict[str, Any] = {"ref": ref}
        if inputs:
            payload["inputs"] = inputs

        logger.info(f"Triggering workflow {workflow_id} in {owner}/{repo} on ref {ref}")
        logger.debug(f"Workflow trigger payload: {json.dumps(payload)}")

        try:
            self.github_client.make_request(
                method="POST",
                endpoint=f"repos/{owner}/{repo}/actions/workflows/{workflow_id}/dispatches",
                repository=repo,
                json=payload,
            )
        except Exception as e:
            if getattr(e, 'response', None) is not None:
                try:
                    details = e.response.json()
                except Exception:
                    details = e.response.text
                logger.error(f"Error triggering workflow {workflow_id}: {e.response.status_code} - {details}")
            else:
                logger.error(f"Error triggering workflow {workflow_id}: {e}", exc_info=True)
            raise

        logger.info(f"Successfully triggered workflow {workflow_id}")
        return True
