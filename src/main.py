from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.responses import StreamingResponse

from runtime import AgentRuntime
from schema import (
    CreateSessionRequest,
    CreateSessionResponse,
    RunSSERequest,
)


class Server(FastAPI):
    def __init__(self, title="agent", **kwargs):
        super().__init__(lifespan=self.lifespan, title=title, **kwargs)
        self._create_routes()
        self.runtime = AgentRuntime(app_name="my-fastapi-adk-service")

    @asynccontextmanager
    async def lifespan(self, app: FastAPI):
        yield

    async def health(self) -> dict[str, str]:
        return {"status": "ok"}

    async def create_session(self, req: CreateSessionRequest) -> CreateSessionResponse:
        result = await self.runtime.create_session(
            user_id=req.user_id,
            session_id=req.session_id,
            state=req.state,
        )
        return CreateSessionResponse(**result)

    async def run_sse(self, req: RunSSERequest) -> StreamingResponse:
        async def event_stream():
            try:
                async for chunk in self.runtime.run_sse(
                    user_id=req.user_id,
                    session_id=req.session_id,
                    message=req.message,
                ):
                    yield chunk
            except ValueError as exc:
                # Session not found, etc.
                yield (
                    "event: error\n"
                    f'data: {{"error":"ValueError","message":"{str(exc)}"}}\n\n'
                )

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    def _create_routes(self):
        self.add_api_route("/health", self.health, methods=["GET"])
        self.add_api_route(
            "/create_session",
            self.create_session,
            methods=["POST"],
            response_model=CreateSessionResponse,
        )
        self.add_api_route("/run_sse", self.run_sse, methods=["POST"])


if __name__ == "__main__":
    app = Server()
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)
