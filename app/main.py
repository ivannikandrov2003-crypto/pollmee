from collections.abc import Awaitable, Callable

import uvicorn
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.auth import router as accounts_router
from app.api.routes.interviews import router as interviews_router
from app.core.config import get_settings
from app.core.errors import (
    AccessError,
    ApplicationError,
    ExternalServiceError,
    ExternalServiceTimeoutError,
    ExternalServiceUnavailableError,
    InsufficientBiographiesError,
    InterviewNotFoundError,
    InvalidInterviewStateError,
)


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(title=settings.app_name, version="0.1.0")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.frontend_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(interviews_router)
    application.include_router(interviews_router, prefix=settings.api_prefix)
    application.include_router(accounts_router, prefix=settings.api_prefix)

    @application.middleware("http")
    async def private_responses(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response: Response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @application.get("/health", tags=["system"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.exception_handler(ApplicationError)
    async def application_error_handler(
        request: Request, exc: ApplicationError
    ) -> JSONResponse:
        del request
        status_code = 400
        if isinstance(exc, AccessError):
            status_code = exc.status
        elif isinstance(exc, InterviewNotFoundError):
            status_code = 404
        elif isinstance(exc, InvalidInterviewStateError):
            status_code = 409
        elif isinstance(exc, InsufficientBiographiesError):
            status_code = 422
        elif isinstance(exc, ExternalServiceTimeoutError):
            status_code = 504
        elif isinstance(exc, ExternalServiceUnavailableError):
            status_code = 503
        elif isinstance(exc, ExternalServiceError):
            status_code = 502
        return JSONResponse(status_code=status_code, content={"detail": str(exc)})

    return application


app = create_app()


def run() -> None:
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)


if __name__ == "__main__":
    run()
