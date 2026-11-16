import os
from dataclasses import dataclass

import anthropic
from dotenv import load_dotenv

load_dotenv()

MODEL = "claude-haiku-5-5"
DEFAULT_MAX_TOKENS = 1000


class LLMError(Exception):
    """Raised when there is an error interacting with the LLM."""


@dataclass
class Reply:
    text: str
    input_tokens: int
    output_tokens: int


def ask(
    user: str,
    system: str = "",
    model: str = MODEL,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> Reply:
    """Send one message to the model and return its reply with the token counts."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise LLMError("ANTHROPIC_API_KEY is not set in the environment. Put it in the .env file.")

    request = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": user}],
    }
    if system:
        request["system"] = system

    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    try:
        message = client.messages.create(**request)
    except anthropic.APIConnectionError as err:
        raise LLMError("Could not reach the API. Check your internet connection.") from err
    except anthropic.AuthenticationError as err:
        raise LLMError("The API key was rejected. Check ANTHROPIC_API_KEY.") from err
    except anthropic.RateLimitError as err:
        raise LLMError("Rate limit reached. Wait a moment and try again.") from err
    except anthropic.APIStatusError as err:
        raise LLMError(f"The API returned an error (status {err.status_code}).") from err

    if message.stop_reason == "max_tokens":
        raise LLMError(
            f"The reply was cut off at max_tokens={max_tokens}. Try a higher max_tokens."
        )

    text = "".join(block.text for block in message.content if block.type == "text")
    if not text:
        raise LLMError(
            f"The model returned no text (stop reason: {message.stop_reason}). "
            "Try a higher max_tokens."
        )
    return Reply(
        text=text,
        input_tokens=message.usage.input_tokens,
        output_tokens=message.usage.output_tokens,
    )