from enum import StrEnum


class Role(StrEnum):
    USER = "user"
    SUPPLIER = "supplier"
    MANAGER = "manager"
    ADMIN = "admin"
