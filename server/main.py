import json
import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from agent.run import stream_agent

app = FastAPI()
logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)


# The page sends a message. Stream model output as it is generated.
@app.post("/api/chat", response_class=StreamingResponse)
def chat(request: ChatRequest) -> StreamingResponse:
    def events():
        try:
            for event in stream_agent(request.message):
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as error:
            logger.exception("Agent stream failed")
            message = (
                "The AI provider limit was reached. Check your Google AI Studio "
                "quota and billing, or try again later."
                if (
                    getattr(error, "status_code", None) == 429
                    or getattr(error, "code", None) == 429
                )
                else (
                    "The agent couldn't complete the request. "
                    "Check the server terminal and try again."
                )
            )
            yield (
                "data: "
                + json.dumps({"type": "error", "message": message})
                + "\n\n"
            )
            return
        yield 'data: {"type":"done"}\n\n'

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# Any error we didn't expect ends up here. The details go to the terminal.
@app.exception_handler(Exception)
def unexpected_error(request: Request, error: Exception) -> JSONResponse:
    message = "Something went wrong. Look in the server terminal."
    return JSONResponse(status_code=500, content={"error": message})
