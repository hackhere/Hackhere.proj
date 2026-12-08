"""Field rules shared by request models (API contract sections 1 and 5.2)."""

import re
from typing import Annotated

from pydantic import AfterValidator, StringConstraints

PHONE_PATTERN = r"^[6-9][0-9]{9}$"
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


def _check_password(value: str) -> str:
    if not (re.search(r"[A-Za-z]", value) and re.search(r"[0-9]", value)):
        raise ValueError("Password needs at least one letter and one number.")
    return value


# Ten digits starting with 6-9, no +91 (the app strips it before sending).
Phone = Annotated[str, StringConstraints(pattern=PHONE_PATTERN)]
# Trimmed and compared ignoring case.
Email = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, max_length=254, pattern=EMAIL_PATTERN),
]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
NewPassword = Annotated[
    str, StringConstraints(min_length=8, max_length=128), AfterValidator(_check_password)
]
