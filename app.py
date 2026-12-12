"""Render-ready Gradio web application for the Google ADK Digital Twin agent."""

from __future__ import annotations

import logging
import os
import uuid
from collections import OrderedDict
from typing import Any

import gradio as gr
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types as genai_types

from digital_twin import WELCOME_MESSAGE, root_agent

APP_NAME = "digital_twin"
DEFAULT_LOCAL_PORT = 7860
MAX_TRACKED_SESSIONS = 1000


def is_render_environment() -> bool:
    """Return True when running inside Render's hosted environment."""
    return os.getenv("RENDER", "").lower() == "true"


class DigitalTwinChatApp:
    """Bridges Gradio's ChatInterface with the Google ADK Runner with per-visitor sessions."""

    def __init__(self) -> None:
        self.runner = Runner(
            agent=root_agent,
            app_name=APP_NAME,
            session_service=InMemorySessionService(),
            auto_create_session=True,
        )
        self._sessions: OrderedDict[str, str] = OrderedDict()

    @staticmethod
    def _extract_text(message: Any) -> str:
        if isinstance(message, str):
            return message
        if isinstance(message, dict) and "text" in message:
            return str(message["text"])
        if isinstance(message, list):
            parts = [
                str(item.get("text", ""))
                for item in message
                if isinstance(item, dict) and item.get("type") == "text"
            ]
            return "\n".join(part for part in parts if part)
        return str(message)

    @staticmethod
    def _initial_messages() -> list[dict[str, str]]:
        return [{"role": "assistant", "content": WELCOME_MESSAGE}]

    def _get_or_reset_session(self, visitor_key: str, *, reset: bool) -> str:
        """Return an isolated ADK session ID per browser visitor, rotating on new chats."""
        if reset or visitor_key not in self._sessions:
            self._sessions[visitor_key] = str(uuid.uuid4())
        self._sessions.move_to_end(visitor_key)
        while len(self._sessions) > MAX_TRACKED_SESSIONS:
            self._sessions.popitem(last=False)
        return self._sessions[visitor_key]

    async def chat(
        self,
        message: Any,
        history: list[dict[str, Any]],
        request: gr.Request | None = None,
    ) -> str:
        """Send a visitor message to the ADK Digital Twin agent and return its reply."""
        visitor_key = (
            request.session_hash if request is not None and request.session_hash else "default"
        )
        has_user_turn = any(
            isinstance(entry, dict) and entry.get("role") == "user" for entry in history
        )
        session_id = self._get_or_reset_session(visitor_key, reset=not has_user_turn)

        user_content = genai_types.Content(
            role="user",
            parts=[genai_types.Part.from_text(text=self._extract_text(message))],
        )

        final_reply = ""
        async for event in self.runner.run_async(
            user_id=visitor_key,
            session_id=session_id,
            new_message=user_content,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                text_parts = [part.text for part in event.content.parts if part.text]
                if text_parts:
                    final_reply = "\n".join(text_parts)

        return final_reply

    def create_interface(self) -> gr.ChatInterface:
        """Build the Gradio ChatInterface with an initial welcome message."""
        chatbot = gr.Chatbot(value=self._initial_messages())
        return gr.ChatInterface(
            fn=self.chat,
            chatbot=chatbot,
            title="Digital Twin — Grégoire Bärtschi",
            description="Ask me about my career, background, skills, and achievements.",
        )

    def launch(self) -> None:
        """Launch the Gradio web server configured for local dev or Render hosting."""
        on_render = is_render_environment()
        server_name = os.getenv("GRADIO_SERVER_NAME", "0.0.0.0")
        server_port = int(
            os.getenv("PORT") or os.getenv("GRADIO_SERVER_PORT") or str(DEFAULT_LOCAL_PORT)
        )
        open_browser = not on_render and os.getenv("OPEN_BROWSER", "true").lower() == "true"

        self.create_interface().launch(
            server_name=server_name,
            server_port=server_port,
            inbrowser=open_browser,
            show_error=not on_render,
            ssr_mode=False,
        )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    DigitalTwinChatApp().launch()


if __name__ == "__main__":
    main()
