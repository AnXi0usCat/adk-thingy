from __future__ import annotations

import logging
import json
from typing import Any
from contextlib import aclosing

from fastapi.responses import StreamingResponse
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from agent import root_agent
from src.schema import RunSSERequest

logger = logging.getLogger(__name__)


class AgentRuntime:
    """
    Thin wrapper around ADK runtime objects.

    One instance per process is fine for local/dev with InMemorySessionService.
    For production, swap the session service implementation first.
    """

    def __init__(self, app_name: str = "my-fastapi-adk-service") -> None:
        self.app_name = app_name
        self.session_service = InMemorySessionService()
        self.runner = Runner(
            app_name=self.app_name,
            agent=root_agent,
            session_service=self.session_service,
        )

    async def create_session(
        self,
        user_id: str,
        session_id: str | None = None,
        state: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        session = await self.session_service.create_session(
            app_name=self.app_name,
            user_id=user_id,
            session_id=session_id,
            state=state,
        )

        return {
            "app_name": session.app_name,
            "user_id": session.user_id,
            "session_id": session.id,
            "state": session.state if getattr(session, "state", None) else None,
        }

    async def _ensure_session(self, user_id: str, session_id: str) -> None:
        session = await self.session_service.get_session(
            app_name=self.app_name,
            user_id=user_id,
            session_id=session_id,
        )
        if session is None:
            raise ValueError(
                f"Session not found: user_id={user_id}, session_id={session_id}"
            )

    async def run_sse(self, req: RunSSERequest) -> StreamingResponse:
        """
        Streams normalized SSE events.

        We intentionally emit a stable, app-owned event format instead of
        exposing raw ADK event objects over the wire.
        """
        await self._ensure_session(user_id=req.user_id, session_id=req.session_id)

        async def event_generator():
            async with aclosing(
                self.runner.run_async(
                    user_id=req.user_id,
                    session_id=req.session_id,
                    new_message=req.new_message,
                    run_config=RunConfig(streaming_mode=StreamingMode.SSE),
                    invocation_id=req.invocation_id,
                )
            ) as agen:
                try:
                    async for event in agen:
                        events_to_stream = [event]
                        if (
                            not req.function_call_event_id
                            and event.actions.artifact_delta
                            and event.content
                            and event.content.parts
                        ):
                            content_event = event.model_copy(deep=True)
                            content_event.actions.artifact_delta = {}
                            events_to_stream = [content_event,]

                        for event_to_stream in events_to_stream:
                          sse_event = event_to_stream.model_dump_json(
                              exclude_none=True,
                              by_alias=True,
                          )
                          logger.info(
                              "Generated event in agent run streaming: %s", sse_event
                          )
                          yield f"data: {sse_event}\n\n"

                except Exception as e:
                    logger.exception("Error in event_generator: %s", e)
                    yield f"data: {json.dumps({'error': str(e)})}\n\n"

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )
