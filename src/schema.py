from typing import Any
from pydantic import BaseModel, Field
from google.genai import types as genai_types


class CreateSessionRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    session_id: str | None = None
    state: dict[str, Any] | None = None


class CreateSessionResponse(BaseModel):
    app_name: str
    user_id: str
    session_id: str
    state: dict[str, Any] | None = None


class RunSSERequest(BaseModel):
    app_name: str = Field(..., min_length=1)
    user_id: str = Field(..., min_length=1)
    session_id: str = Field(..., min_length=1)

    # Send the ADK/GenAI message object directly.
    # This keeps your server close to ADK's native runtime API.
    new_message: genai_types.Content

    # Optional state patch for the session/run.
    state_delta: dict[str, Any] | None = None

    # Whether to request SSE-style streaming from ADK.
    streaming: bool = True

    # Optional correlation/request ID.
    invocation_id: str | None = None

    # You can keep this out for now since you're skipping artifacts/tool-call replay.
    function_call_event_id: str | None = None
