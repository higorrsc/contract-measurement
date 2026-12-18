"""Shared domain exception hierarchy."""


class DomainError(Exception):
    """Base exception for all domain and business rule violations."""


class DomainValidationError(DomainError):
    """Raised when domain input or invariant validation fails."""


class NotFoundError(DomainError):
    """Raised when a requested domain entity does not exist."""


class ConflictError(DomainError):
    """Raised when an operation conflicts with current entity or ledger state."""


class ForbiddenError(DomainError):
    """Raised when an actor is not permitted to perform a domain action."""


class UnauthorizedError(DomainError):
    """Raised when authentication credentials or tokens are invalid."""
