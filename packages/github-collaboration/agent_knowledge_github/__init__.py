"""Process-free GitHub collaboration plugin (`ak-github`)."""

from .api import (
    PERMISSION_GUIDANCE,
    GitHubAPI,
    GitHubError,
    issue_number,
    reject_secrets_and_paths,
    repository_name,
    sanitize_error_text,
    text_field,
    utf8_stdio,
)
from .knowledge import (
    fetch_knowledge_reference,
    fetch_repository_context,
    parse_context_index_paths,
    read_knowledge_document,
    verify_proposal_against_remote,
)
from .tools import (
    CollaborationTools,
    compute_task_digest,
    parse_progress_comment,
    pr_view,
    progress_payload_digest,
    task_view,
)

__version__ = "0.1.0"

__all__ = [
    "CollaborationTools",
    "GitHubAPI",
    "GitHubError",
    "PERMISSION_GUIDANCE",
    "compute_task_digest",
    "fetch_knowledge_reference",
    "fetch_repository_context",
    "issue_number",
    "parse_context_index_paths",
    "parse_progress_comment",
    "pr_view",
    "progress_payload_digest",
    "read_knowledge_document",
    "reject_secrets_and_paths",
    "repository_name",
    "sanitize_error_text",
    "task_view",
    "text_field",
    "utf8_stdio",
    "verify_proposal_against_remote",
]
