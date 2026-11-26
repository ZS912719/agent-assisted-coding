"""Shared dispatch policy for local clients and the MCP transport."""

import inspect

from .errors import Denied, KnowledgeError

AGENT_METHODS = {"start_task", "task", "update_task", "claim_task", "restart_task", "evidence", "search", "impact", "propose", "proposal", "review_packet", "announce", "load_offer"}
OPERATOR_METHODS = AGENT_METHODS | {"create_space", "invalidate", "review", "grant", "publish"}


class Client:
    def __init__(self, service, agent=False):
        self.service = service
        self.methods = AGENT_METHODS if agent else OPERATOR_METHODS

    def call(self, method, arguments):
        if method not in self.methods:
            raise Denied("Operation not exposed by this transport")
        function = getattr(self.service, method)
        try:
            inspect.signature(function).bind(**arguments)
        except TypeError as error:
            raise KnowledgeError(str(error)) from error
        return function(**arguments)

    def schemas(self):
        tools = []
        integers = {"expected", "seconds", "limit", "fence"}
        objects = {"code_snapshot", "scope", "reference"}
        arrays = {"changes", "targets", "required_ids", "limitations"}
        for name in sorted(self.methods):
            parameters = inspect.signature(getattr(self.service, name)).parameters
            properties = {key: {"type": "integer" if key in integers else "object" if key in objects else "array" if key in arrays else "string"} for key in parameters}
            for key in arrays & properties.keys():
                properties[key]["items"] = {"type": "object" if key == "changes" else "string"}
            tools.append({"name": name, "description": f"Knowledge service: {name}. OS identity and server ACLs apply. Guidance mode does not enforce context loading.", "inputSchema": {"type": "object", "properties": properties, "required": [key for key, value in parameters.items() if value.default is inspect.Parameter.empty], "additionalProperties": False}})
        return tools
