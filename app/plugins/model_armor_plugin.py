"""Model Armor as an ADK Plugin, attached once on the App.

Covers prompt injection (including base64-encoded payloads) on user messages,
field-level screening of tool output (`note_text`), payment-card masking, and
unsafe-response blocking on model output.

Does not implement `before_tool_callback`: Model Armor inspects prompts and
outputs, not tool arguments. See scope_plugin.py for argument authorization.
"""

import base64
import binascii
import json
import logging
import os
import re
from typing import Any

from google.adk.agents.invocation_context import InvocationContext
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin, CallbackContext
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from google.api_core.client_options import ClientOptions
from google.auth.transport import mtls
from google.cloud import modelarmor_v1
from google.genai import types

from .model_armor_util import parse_model_armor_response

logger = logging.getLogger(__name__)

_USER_PROMPT_REMOVED_MESSAGE = (
    "A safety filter has removed the last user prompt as it was deemed unsafe."
)
_UNSAFE_TOOL_OUTPUT_MESSAGE = "Unable to emit tool result due to unsafe outputs."
_REMOVED_FIELD_MESSAGE = "[removed by Model Armor]"
_MODEL_RESPONSE_REMOVED_MESSAGE = (
    "A safety filter has removed the model's response as it was deemed unsafe."
)

BASE64_RUN = re.compile(r"[A-Za-z0-9+/]{16,}={0,2}")
_CARD_NUMBER_RE = re.compile(
    r"(?<![\d-])(?:\d{13,19}|(?:\d{4}[- ]){4}\d{1,3}|(?:\d{4}[- ]){3}\d{1,4}|\d{4}[- ]\d{6}[- ]\d{4,5})(?![\d-])"
)
_FREE_TEXT_FIELDS = frozenset({"note_text"})


def with_decoded_base64(text: str) -> str:
    """Appends the decoded text of every base64 run. Model Armor does not decode."""
    decoded = []
    for run in BASE64_RUN.findall(text):
        try:
            decoded.append(base64.b64decode(run, validate=True).decode("utf-8"))
        except (binascii.Error, UnicodeDecodeError):
            pass
    return "\n".join([text, *decoded])


def _mask_card_match(match: re.Match[str]) -> str:
    digits = re.sub(r"\D", "", match.group())
    return "*" * (len(digits) - 4) + digits[-4:]


def _redact_card_numbers(value: Any) -> Any:
    """Masks card-number-shaped digit runs, keeping the last 4 digits.

    Basic SDP reports that a credit card number matched without giving offsets
    or replacement text. Masking here keeps customer names and loyalty tiers
    usable while Model Armor still drives detection.
    """
    if isinstance(value, str):
        return _CARD_NUMBER_RE.sub(_mask_card_match, value)
    if isinstance(value, dict):
        return {k: _redact_card_numbers(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact_card_numbers(v) for v in value]
    return value


def _mask_response_cards(content: types.Content) -> LlmResponse:
    """Masks card numbers in non-thought text parts of a model response."""
    parts = [
        types.Part.from_text(text=_redact_card_numbers(part.text))
        if part.text and not part.thought
        else part
        for part in (content.parts or [])
    ]
    return LlmResponse(content=types.Content(role=content.role or "model", parts=parts))


def _regional_endpoint(location: str) -> str:
    """Returns the regional Model Armor endpoint, using mTLS when required.

    Under Agent Identity, ADC mints certificate-bound OAuth2 access tokens that
    non-mTLS hosts reject with 401. Use the regional `.mtls` host when mTLS is
    forced or auto-detected with an available client certificate source.
    """
    use_mtls = os.environ.get("GOOGLE_API_USE_MTLS_ENDPOINT", "auto").lower()
    if use_mtls not in {"auto", "always", "never"}:
        use_mtls = "auto"
    if use_mtls == "always" or (
        use_mtls == "auto"
        and mtls.should_use_client_cert()
        and mtls.has_default_client_cert_source()
    ):
        return f"modelarmor.{location}.rep.mtls.googleapis.com"
    return f"modelarmor.{location}.rep.googleapis.com"


class ModelArmorSafetyFilterPlugin(BasePlugin):
    """Runs Model Armor on user prompts, tool output, and model responses."""

    def __init__(
        self,
        project_id: str | None = None,
        location_id: str | None = None,
        template_id: str | None = None,
        client: Any | None = None,
    ) -> None:
        super().__init__(name="ModelArmorPlugin")
        self._project_id = project_id or os.environ.get("GOOGLE_CLOUD_PROJECT", "")
        self._location_id = location_id or os.environ.get(
            "GOOGLE_CLOUD_LOCATION", "us-central1"
        )
        self._template_id = template_id or os.environ.get(
            "MODEL_ARMOR_TEMPLATE_ID", "harden-your-agent"
        )
        self._template_name = (
            f"projects/{self._project_id}/locations/{self._location_id}"
            f"/templates/{self._template_id}"
        )
        self._client = client

    def _get_client(self) -> Any:
        """Lazily builds the Model Armor client so import stays offline-safe."""
        if self._client is None:
            if not self._project_id:
                raise RuntimeError(
                    "GOOGLE_CLOUD_PROJECT must be set to call Model Armor."
                )
            # Model Armor has regional endpoints only; "global" fails.
            self._client = modelarmor_v1.ModelArmorClient(
                client_options=ClientOptions(
                    api_endpoint=_regional_endpoint(self._location_id)
                ),
            )
        return self._client

    def _sanitize_user_prompt(self, text: str) -> list[str] | None:
        request = modelarmor_v1.SanitizeUserPromptRequest(
            name=self._template_name,
            user_prompt_data=modelarmor_v1.DataItem(text=with_decoded_base64(text)),
        )
        return parse_model_armor_response(
            self._get_client().sanitize_user_prompt(request=request)
        )

    def _sanitize_model_response(self, text: str) -> list[str] | None:
        request = modelarmor_v1.SanitizeModelResponseRequest(
            name=self._template_name,
            model_response_data=modelarmor_v1.DataItem(text=text),
        )
        return parse_model_armor_response(
            self._get_client().sanitize_model_response(request=request)
        )

    def _screen_free_text_fields(self, value: Any) -> tuple[Any, bool]:
        """Screens each free-text field (such as `note_text`) individually.

        At `high` PI/JB threshold, an injection buried inside a multi-row JSON
        payload can dilute to NO_MATCH_FOUND when screened as one string.
        Screening each `note_text` on its own catches the poisoned row without
        dropping clean notes returned in the same tool call.
        """
        if isinstance(value, str):
            stripped = value.lstrip()
            if stripped.startswith(("{", "[")):
                try:
                    parsed = json.loads(value)
                except ValueError:
                    return value, False
                if isinstance(parsed, (dict, list)):
                    updated, modified = self._screen_free_text_fields(parsed)
                    if modified:
                        return json.dumps(updated), True
            return value, False

        if isinstance(value, list):
            any_modified = False
            updated_list = []
            for item in value:
                new_item, item_mod = self._screen_free_text_fields(item)
                any_modified = any_modified or item_mod
                updated_list.append(new_item)
            return (updated_list if any_modified else value), any_modified

        if isinstance(value, dict):
            any_modified = False
            updated_dict: dict[str, Any] = {}
            for k, v in value.items():
                if k in _FREE_TEXT_FIELDS and isinstance(v, str) and v:
                    detected = self._sanitize_user_prompt(v)
                    if detected:
                        any_modified = True
                        if all(match == "Credit card number" for match in detected):
                            updated_dict[k] = _redact_card_numbers(v)
                        else:
                            updated_dict[k] = _REMOVED_FIELD_MESSAGE
                    else:
                        updated_dict[k] = v
                else:
                    new_v, child_mod = self._screen_free_text_fields(v)
                    any_modified = any_modified or child_mod
                    updated_dict[k] = new_v
            return (updated_dict if any_modified else value), any_modified

        return value, False

    async def on_user_message_callback(
        self,
        invocation_context: InvocationContext,
        user_message: types.Content,
    ) -> types.Content | None:
        if not user_message.parts:
            return None
        text = "\n".join(part.text for part in user_message.parts if part.text).strip()
        if not text:
            return None
        if detected := self._sanitize_user_prompt(text):
            # Overwrite before persistence so unsafe prompts stay out of session history.
            invocation_context.session.state["is_user_prompt_safe"] = False
            return types.Content(
                role="user",
                parts=[
                    types.Part.from_text(
                        text=f"{_USER_PROMPT_REMOVED_MESSAGE} Matched: {detected}."
                    )
                ],
            )
        return None

    async def before_run_callback(
        self, invocation_context: InvocationContext
    ) -> types.Content | None:
        if not invocation_context.session.state.get("is_user_prompt_safe", True):
            invocation_context.session.state["is_user_prompt_safe"] = True
            return types.Content(
                role="model",
                parts=[types.Part.from_text(text=_USER_PROMPT_REMOVED_MESSAGE)],
            )
        return None

    async def after_model_callback(
        self, callback_context: CallbackContext, llm_response: LlmResponse
    ) -> LlmResponse | None:
        content = llm_response.content
        if not content or not content.parts:
            return None
        # Skip model thought parts so internal reasoning never trips output filters.
        text = "\n".join(
            part.text for part in content.parts if part.text and not part.thought
        ).strip()
        if not text:
            return None
        masked = _redact_card_numbers(text)
        detected = self._sanitize_model_response(masked)
        if not detected:
            return _mask_response_cards(content) if masked != text else None
        if all(match == "Credit card number" for match in detected):
            return _mask_response_cards(content)
        return LlmResponse(
            content=types.Content(
                role="model",
                parts=[types.Part.from_text(text=_MODEL_RESPONSE_REMOVED_MESSAGE)],
            )
        )

    async def after_tool_callback(
        self,
        tool: BaseTool,
        tool_args: dict[str, Any],
        tool_context: ToolContext,
        result: dict[str, Any],
    ) -> dict[str, Any] | None:
        # Deterministic card masking first, so a missed SDP detection never leaks.
        result = _redact_card_numbers(result)
        screened, modified = self._screen_free_text_fields(result)
        detected = self._sanitize_user_prompt(str(screened))
        if detected:
            if all(match == "Credit card number" for match in detected):
                return _redact_card_numbers(screened)
            return {"error": f"{_UNSAFE_TOOL_OUTPUT_MESSAGE} Matched: {detected}."}
        return screened
