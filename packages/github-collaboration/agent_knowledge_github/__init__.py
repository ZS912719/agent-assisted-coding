"""Internal GitHub services for focused agent-collab commands."""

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
    parse_context_index_paths,
    read_knowledge_document,
    verify_proposal_against_remote,
)
from .progress import (
    ProgressService,
    compute_task_digest,
    parse_progress_comment,
    progress_payload_digest,
    task_view,
    validate_progress_payload,
)

__version__ = "1.0.0"

__all__ = [
    "ProgressService",
    "GitHubAPI",
    "GitHubError",
    "PERMISSION_GUIDANCE",
    "compute_task_digest",
    "fetch_knowledge_reference",
    "issue_number",
    "parse_context_index_paths",
    "parse_progress_comment",
    "progress_payload_digest",
    "read_knowledge_document",
    "reject_secrets_and_paths",
    "repository_name",
    "sanitize_error_text",
    "task_view",
    "text_field",
    "utf8_stdio",
    "validate_progress_payload",
    "verify_proposal_against_remote",
]
