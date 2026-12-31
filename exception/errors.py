class FinOpsError(Exception):
    """Base class for all errors of this project."""


class NotFoundError(FinOpsError):
    """An ID does not exist."""


class DuplicateRecordError(FinOpsError):
    """The record already exists (for example BR1)."""


class InvalidStatusError(FinOpsError):
    """A status change is not allowed (BR4)."""


class InvalidInputError(FinOpsError):
    """A value typed by the user is not acceptable."""