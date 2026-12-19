"""FastAPI composition root, middleware, exception handlers, and health probes."""

from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse
from opentelemetry import trace
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from src._shared.domain.exceptions import (
    ConflictError,
    DomainError,
    DomainValidationError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
)
from src._shared.infrastructure.config import Settings, get_settings
from src.access.infrastructure.repositories import SqlAlchemyAccessUnitOfWork
from src.access.presentation.router import router as access_router
from src.allocation.infrastructure.repositories import SqlAlchemyAllocationUnitOfWork
from src.allocation.presentation.router import router as allocation_router
from src.analytics.infrastructure.sql_views import SqlAlchemyAnalyticsQueryAdapter
from src.analytics.presentation.router import router as analytics_router
from src.contract.infrastructure.repositories import SqlAlchemyContractUnitOfWork
from src.contract.presentation.router import router as contract_router
from src.cost_center.infrastructure.repositories import SqlAlchemyCostCenterUnitOfWork
from src.cost_center.presentation.router import router as cost_center_router
from src.infrastructure.database.session import (
    create_engine,
    create_session_factory,
)
from src.measurement.infrastructure.repositories import SqlAlchemyMeasurementUnitOfWork
from src.measurement.presentation.router import router as measurement_router
from src.vendor.infrastructure.repositories import SqlAlchemyVendorUnitOfWork
from src.vendor.presentation.router import router as vendor_router

_tracer = trace.get_tracer("contract_measurement.api")

_EXCEPTION_STATUS_MAP: dict[type[DomainError], int] = {
    DomainValidationError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    UnauthorizedError: status.HTTP_401_UNAUTHORIZED,
    ForbiddenError: status.HTTP_403_FORBIDDEN,
    NotFoundError: status.HTTP_404_NOT_FOUND,
    ConflictError: status.HTTP_409_CONFLICT,
}


def _register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def domain_error_handler(_: Request, exc: DomainError) -> JSONResponse:
        status_code = _EXCEPTION_STATUS_MAP.get(type(exc), status.HTTP_400_BAD_REQUEST)
        return JSONResponse(
            status_code=status_code,
            content={"detail": str(exc)},
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(_: Request, __: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error."},
        )


def _register_middlewares(app: FastAPI) -> None:
    @app.middleware("http")
    async def correlation_and_tracing_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid4())
        with _tracer.start_as_current_span(
            f"{request.method} {request.url.path}"
        ) as span:
            span.set_attribute("http.request_id", request_id)
            response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


def _register_health_routes(app: FastAPI) -> None:
    @app.get("/health/live", tags=["health"])
    async def liveness_probe() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/health/ready", tags=["health"])
    async def readiness_probe(request: Request) -> JSONResponse:
        session_factory = getattr(request.app.state, "session_factory", None)
        if session_factory is None:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"status": "not_ready"},
            )
        try:
            async with session_factory() as session:
                await session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"status": "not_ready"},
            )
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "ready"},
        )


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct and wire the FastAPI application."""
    resolved_settings = settings if settings is not None else get_settings()

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncGenerator[None]:
        engine = create_engine(resolved_settings.database_url)
        session_factory = create_session_factory(engine)
        app_instance.state.engine = engine
        app_instance.state.session_factory = session_factory
        app_instance.state.access_uow_factory = lambda: SqlAlchemyAccessUnitOfWork(
            session_factory
        )
        app_instance.state.vendor_uow_factory = lambda: SqlAlchemyVendorUnitOfWork(
            session_factory
        )
        app_instance.state.cost_center_uow_factory = lambda: (
            SqlAlchemyCostCenterUnitOfWork(session_factory)
        )
        app_instance.state.contract_uow_factory = lambda: SqlAlchemyContractUnitOfWork(
            session_factory
        )
        app_instance.state.allocation_uow_factory = lambda: (
            SqlAlchemyAllocationUnitOfWork(session_factory)
        )
        app_instance.state.measurement_uow_factory = lambda: (
            SqlAlchemyMeasurementUnitOfWork(session_factory)
        )
        app_instance.state.analytics_queries = SqlAlchemyAnalyticsQueryAdapter(
            session_factory
        )
        try:
            yield
        finally:
            await engine.dispose()

    app = FastAPI(
        title="Contract Measurement & Cost Allocation API",
        version="0.1.0",
        lifespan=lifespan,
    )
    _register_exception_handlers(app)
    _register_middlewares(app)
    _register_health_routes(app)

    for router in (
        access_router,
        vendor_router,
        cost_center_router,
        contract_router,
        allocation_router,
        measurement_router,
        analytics_router,
    ):
        app.include_router(router)

    return app


app = create_app()
