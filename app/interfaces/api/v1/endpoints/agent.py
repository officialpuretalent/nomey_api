"""
POST /v1/agent/message — the single endpoint for all AI interactions.

Accepts text + optional files (image, PDF, audio).
Returns a Server-Sent Events stream.

Flutter sends:
  - session_id: UUID string (or "new" for a fresh session)
  - user_id: Firebase UID
  - message: user's text
  - files[]: optional attachments

The graph pauses at interrupt() points and emits a special SSE event.
Flutter resumes the graph by sending the same session_id with the user's reply.
"""

from __future__ import annotations

import base64
import json
import uuid
from typing import AsyncIterator, Optional

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from pypdf import PdfReader
import io

router = APIRouter()


async def _extract_pdf_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


async def _preprocess_files(
    files: list[UploadFile],
    text: str,
) -> tuple[str, Optional[str], Optional[str]]:
    """
    Returns (augmented_text, image_base64, image_mime_type).
    - Images → base64 (passed to Gemini Vision)
    - PDFs / docx → extracted text appended to message
    - Audio → base64 (Gemini natively handles audio)
    """
    image_base64: Optional[str] = None
    image_mime_type: Optional[str] = None
    extra_text = ""

    for file in files:
        content = await file.read()
        mime = file.content_type or ""

        if mime.startswith("image/"):
            image_base64 = base64.b64encode(content).decode()
            image_mime_type = mime

        elif mime == "application/pdf":
            extracted = await _extract_pdf_text(content)
            extra_text += f"\n\n[Attached document]:\n{extracted}"

        elif mime in (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ):
            from docx import Document
            doc = Document(io.BytesIO(content))
            extracted = "\n".join(p.text for p in doc.paragraphs)
            extra_text += f"\n\n[Attached document]:\n{extracted}"

        elif mime.startswith("audio/"):
            # Pass audio as base64 — Gemini 2.0+ natively transcribes audio
            image_base64 = base64.b64encode(content).decode()
            image_mime_type = mime

    return text + extra_text, image_base64, image_mime_type


async def _stream_graph(
    agent,
    input_payload,
    config: dict,
) -> AsyncIterator[str]:
    """
    Stream graph updates as SSE events.

    Event types emitted to the client:
      text_delta          — incremental text from chat / save nodes
      transaction_draft   — extracted transaction summary
      clarification       — agent needs more info (graph paused)
      confirmation        — agent ready to save (graph paused, awaiting confirm)
      saved               — transaction written to DB
      query_results       — list of transactions returned
      done                — stream complete
      error               — something went wrong
    """
    async for chunk in agent.astream(
        input_payload,
        config=config,
        stream_mode="updates",
    ):
        # chunk is {"node_name": {state_updates}}
        for node_name, updates in chunk.items():

            if node_name == "__interrupt__":
                # LangGraph surfaces interrupt() payloads here
                for interrupt_obj in updates:
                    payload = interrupt_obj.value if hasattr(interrupt_obj, "value") else interrupt_obj
                    event_type = payload.get("type", "clarification") if isinstance(payload, dict) else "clarification"
                    yield f"event: {event_type}\ndata: {json.dumps(payload, default=str)}\n\n"
                continue

            if node_name == "chat" and updates.get("response_text"):
                yield f"event: text_delta\ndata: {json.dumps({'text': updates['response_text']})}\n\n"

            elif node_name == "extract_transaction" and updates.get("transaction_draft"):
                yield f"event: transaction_draft\ndata: {json.dumps(updates['transaction_draft'], default=str)}\n\n"

            elif node_name == "save_transaction":
                if updates.get("saved_transaction_id"):
                    yield f"event: saved\ndata: {json.dumps({'id': updates['saved_transaction_id'], 'text': updates.get('response_text', '')})}\n\n"

            elif node_name == "query_transactions":
                payload = {
                    "results": updates.get("query_results", []),
                    "text": updates.get("response_text", ""),
                }
                yield f"event: query_results\ndata: {json.dumps(payload, default=str)}\n\n"

    yield f"event: done\ndata: {json.dumps({'session_id': config['configurable']['thread_id']})}\n\n"


@router.post("/agent/message")
async def agent_message(
    request: Request,
    session_id: str = Form(default="new"),
    user_id: str = Form(...),
    message: str = Form(default=""),
    resume: Optional[bool] = Form(default=None),  # True = user confirmed, False = cancelled
    files: list[UploadFile] = File(default=[]),
):
    """
    Main AI endpoint. Accepts text + optional files. Returns SSE stream.

    - First turn: send session_id="new", message="...", files=[]
    - Clarification turn: send same session_id, message="<answer>"
    - Confirmation turn: send same session_id, resume=true (confirm) or resume=false (cancel)
    """
    agent = request.app.state.agent

    # Resolve session ID
    thread_id = str(uuid.uuid4()) if session_id == "new" else session_id
    config = {"configurable": {"thread_id": thread_id}}

    async def event_stream():
        try:
            # ── Resume path (user confirmed or cancelled) ──────────────────
            if resume is not None:
                async for event in _stream_graph(agent, Command(resume=resume), config):
                    yield event
                return

            # ── New message path ───────────────────────────────────────────
            raw_text, image_base64, image_mime_type = await _preprocess_files(files, message)

            # If this is a continuation of a clarification flow, resume the
            # interrupted graph with the new text as the clarification answer.
            state = await agent.aget_state(config)
            is_interrupted = bool(state.next) if state else False

            if is_interrupted:
                # Graph is paused at a clarification interrupt — resume it.
                # The user's message IS the clarification answer.
                async for event in _stream_graph(agent, Command(resume=raw_text), config):
                    yield event
                return

            # Fresh turn — invoke graph with new input
            input_state = {
                "session_id": thread_id,
                "user_id": user_id,
                "raw_text": raw_text,
                "image_base64": image_base64,
                "image_mime_type": image_mime_type,
                "messages": [HumanMessage(content=raw_text)],
                "confirmed": False,
            }

            async for event in _stream_graph(agent, input_state, config):
                yield event

        except Exception as exc:
            import logging
            logging.getLogger(__name__).exception("Agent stream error")
            yield f"event: error\ndata: {json.dumps({'message': str(exc)})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
