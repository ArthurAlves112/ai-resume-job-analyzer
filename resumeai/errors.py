"""Errors whose messages are safe and helpful to show to a user."""


class ResumeAIError(Exception):
    """Base class. ``str(error)`` never contains file contents or stack details."""


class InvalidFileError(ResumeAIError):
    """The upload is the wrong type, too large, corrupt or encrypted."""


class NoTextError(ResumeAIError):
    """The document opened, but no selectable text was found (usually a scan)."""


class InvalidInputError(ResumeAIError):
    """Pasted text is empty, too short or too long to analyze."""
