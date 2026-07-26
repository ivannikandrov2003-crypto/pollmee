class ApplicationError(RuntimeError):
    """Base error safe to translate at the API boundary."""


class InterviewNotFoundError(ApplicationError):
    pass


class InvalidInterviewStateError(ApplicationError):
    pass


class ExternalServiceError(ApplicationError):
    pass


class ExternalServiceUnavailableError(ExternalServiceError):
    pass


class ExternalServiceTimeoutError(ExternalServiceError):
    pass
