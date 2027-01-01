from datetime import datetime, timezone
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

Ident = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]{1,64}$")]
Title = Annotated[str, StringConstraints(strip_whitespace=True,min_length=1,max_length=200)]
Body = Annotated[str, StringConstraints(max_length=16000)]
Status = Literal["pending","running","blocked","done","deferred"]

class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Agent(Input):
    id: Ident
    name: Title
    status: Literal["idle","working","blocked","offline"] = "idle"

class Task(Input):
    title: Title
    description: Body = ""
    agent_id: Ident | None = None

class TaskPatch(Input):
    expected_version: int = Field(ge=1)
    title: Title | None = None
    description: Body | None = None
    agent_id: Ident | None = None
    status: Status | None = None
    progress: int | None = Field(default=None,ge=0,le=100)

    @model_validator(mode="after")
    def check(self):
        if self.model_fields_set == {"expected_version"}:
            raise ValueError("At least one field is required")
        for key in self.model_fields_set - {"agent_id"}:
            if getattr(self,key) is None:
                raise ValueError(key+" cannot be null")
        return self

class Memory(Input):
    agent_id: Ident
    topic: Title
    content: Annotated[str, StringConstraints(strip_whitespace=True,min_length=1,max_length=16000)]

class TaskLease(Input):
    expected_version: int = Field(ge=1)
    agent_id: Ident
    ttl_seconds: int = Field(default=300, ge=5, le=86400)

class TaskHeartbeat(Input):
    lease_owner: Ident
    ttl_seconds: int = Field(default=300, ge=5, le=86400)
    expected_version: int | None = Field(default=None, ge=1)

class TaskCancel(Input):
    expected_version: int = Field(ge=1)
    reason: str | None = Field(default=None, max_length=500)

class TokenCreate(Input):
    name: Title
    role: Literal["operator","readonly","agent"]
    agent_id: Ident | None = None

    @model_validator(mode="after")
    def check(self):
        if self.role == "agent" and not self.agent_id:
            raise ValueError("agent_id is required for agent token")
        if self.role != "agent" and self.agent_id:
            raise ValueError("agent_id is only valid for agent token")
        return self

class Quota(Input):
    agent_id: Ident
    window: Literal["5h","daily","weekly","monthly","custom"]
    used: int = Field(ge=0,le=10**15)
    capacity: int = Field(gt=0,le=10**15)
    source: Title
    observed_at: datetime
    reset_at: datetime | None = None

    @field_validator("observed_at","reset_at")
    @classmethod
    def utc(cls, value):
        if value is None: return None
        if value.tzinfo is None: raise ValueError("Timezone required")
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def check(self):
        if self.reset_at and self.reset_at < self.observed_at:
            raise ValueError("Reset precedes observation")
        return self

    def record(self):
        d = self.model_dump()
        for key in ("observed_at","reset_at"):
            d[key] = d[key].isoformat(timespec="microseconds") if d[key] else None
        return d
