class KnowledgeError(Exception):
    """An actionable domain error."""


class ProcessNotStarted(KnowledgeError):
    """The OS rejected process creation before any client code could execute."""


class Conflict(KnowledgeError):
    """The caller must refresh state before retrying."""


class Denied(KnowledgeError):
    """The trusted transport identity lacks permission."""
