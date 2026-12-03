from pydantic import BaseModel, ConfigDict


class CurrentUserResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    uid: str
    email: str | None
    roles: list[str]
