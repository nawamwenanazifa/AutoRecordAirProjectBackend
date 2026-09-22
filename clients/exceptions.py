"""clients/exceptions.py"""
from core.exceptions import ClientException, ConflictError, NotFound


class ClientNotFound(ClientException, NotFound):
    message = "No client found with the given ID."
    code = "CLIENT_NOT_FOUND"


class ClientAlreadyInTargetStatus(ClientException, ConflictError):
    message = "This client is already in that status."
    code = "CLIENT_ALREADY_IN_STATUS"