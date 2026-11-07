class KnowledgeError(Exception):
    """An actionable domain error."""


class Conflict(KnowledgeError):
    """The caller must refresh state before retrying."""


class Denied(KnowledgeError):
    """The trusted transport identity lacks permission."""
