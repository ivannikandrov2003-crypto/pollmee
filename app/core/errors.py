class ApplicationError(RuntimeError):
    """Base error safe to translate at the API boundary."""


class AccessError(ApplicationError):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


class InterviewNotFoundError(ApplicationError):
    pass


class InvalidInterviewStateError(ApplicationError):
    pass


class InsufficientBiographiesError(ApplicationError):
    pass


class ExternalServiceError(ApplicationError):
    pass


class ExternalServiceUnavailableError(ExternalServiceError):
    pass


class ExternalServiceTimeoutError(ExternalServiceError):
    pass
