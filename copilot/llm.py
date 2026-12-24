import os
from dataclasses import dataclass

import anthropic
from dotenv import load_dotenv

load_dotenv()

MODEL = "claude-haiku-5-5"
DEFAULT_MAX_TOKENS = 1000


class LLMError(Exception):
    """Raised when the language model cannot be called or its reply is unusable."""


@dataclass
class Reply:
    text: str
    input_tokens: int
    output_tokens: int


def call_model(
    messages: list[dict],
    system: str = "",
    tools: list[dict] | None = None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    model: str = MODEL,
):
    """Send a whole conversation to the model, and return its raw reply."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise LLMError("ANTHROPIC_API_KEY is not set. Put it in the .env file.")

    request = {"model": model, "max_tokens": max_tokens, "messages": messages}
    if system:
        request["system"] = system
    if tools:
        request["tools"] = tools

    client = anthropic.Anthropic()
    try:
        return client.messages.create(**request)
    except anthropic.APIConnectionError as err:
        raise LLMError("Could not reach the API. Check your internet connection.") from err
    except anthropic.AuthenticationError as err:
        raise LLMError("The API key was rejected. Check ANTHROPIC_API_KEY.") from err
    except anthropic.RateLimitError as err:
        raise LLMError("Rate limit reached. Wait a moment and try again.") from err
    except anthropic.APIStatusError as err:
        raise LLMError(f"The API returned an error (status {err.status_code}).") from err


def ask(
    user: str,
    system: str = "",
    max_tokens: int = DEFAULT_MAX_TOKENS,
    model: str = MODEL,
) -> Reply:
    """Send one message to the model and return its reply with the token counts."""
    message = call_model(
        [{"role": "user", "content": user}],
        system=system,
        max_tokens=max_tokens,
        model=model,
    )
    # A reply that hit the limit is cut off mid-sentence. The model's hidden thinking counts toward
    # max_tokens too, so a small limit can cut off even a short visible answer.
    if message.stop_reason == "max_tokens":
        raise LLMError(f"The reply was cut off at max_tokens={max_tokens}. Try a higher max_tokens.")
    text = "".join(block.text for block in message.content if block.type == "text")
    return Reply(
        text=text,
        input_tokens=message.usage.input_tokens,
        output_tokens=message.usage.output_tokens,
    )