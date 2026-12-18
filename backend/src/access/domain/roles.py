"""Fixed RBAC roles for the contract measurement platform."""

from enum import StrEnum


class Role(StrEnum):
    """Fixed system roles with non-overlapping responsibilities."""

    OPERATOR = "OPERATOR"
    APPROVER = "APPROVER"
    ADMIN = "ADMIN"
