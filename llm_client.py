"""
Unified LLM client — supports Anthropic and Groq (free tier).

Usage:
  Set ANTHROPIC_API_KEY  → uses Anthropic (claude models)
  Set GROQ_API_KEY       → uses Groq (llama models, free)
  Groq takes priority if both are set and PREFER_GROQ=1

Model mapping (Groq free tier):
  simple  → llama-3.1-8b-instant    (stages 1 & 4)
  complex → llama-3.3-70b-versatile (stages 2 & 3)
"""

import os, json, time

PROVIDER = None  # resolved at first call


def _resolve_provider():
    global PROVIDER
    if PROVIDER:
        return PROVIDER
    prefer_groq = os.environ.get("PREFER_GROQ", "0") == "1"
    has_groq = bool(os.environ.get("GROQ_API_KEY"))
    has_anthropic = bool(os.environ.get("ANTHROPIC_API_KEY"))
    if has_groq and (prefer_groq or not has_anthropic):
        PROVIDER = "groq"
    elif has_anthropic:
        PROVIDER = "anthropic"
    else:
        # Try Groq anyway — SDK picks up GROQ_API_KEY from env
        try:
            import groq as _g
            _g.Groq().models.list()
            PROVIDER = "groq"
        except Exception:
            PROVIDER = "anthropic"  # will fail loudly on first call
    return PROVIDER


# ── Model names ────────────────────────────────────────────────────────────────

GROQ_MODELS = {
    "simple":  "llama-3.3-70b-versatile",   # 8b loops on nested JSON schemas
    "complex": "llama-3.3-70b-versatile",
}

ANTHROPIC_MODELS = {
    "simple":  "claude-haiku-4-5-20251001",
    "complex": "claude-sonnet-4-6",
}


def model_for(complexity: str) -> str:
    """Return the right model name for the current provider."""
    p = _resolve_provider()
    if p == "groq":
        return GROQ_MODELS.get(complexity, GROQ_MODELS["complex"])
    return ANTHROPIC_MODELS.get(complexity, ANTHROPIC_MODELS["complex"])


# ── Core call ──────────────────────────────────────────────────────────────────

def tool_call(
    complexity: str,       # "simple" | "complex"
    system: str,
    user_message: str,
    tool_name: str,
    tool_schema: dict,     # the input_schema / parameters dict
    max_tokens: int = 8192,
) -> tuple[dict, dict]:
    """
    Make a structured tool-call LLM request.
    Returns (result_dict, meta_dict).
    meta has: model, provider, latency_s, input_tokens, output_tokens
    """
    p = _resolve_provider()
    model = model_for(complexity)
    t0 = time.time()

    if p == "groq":
        result, usage = _groq_call(model, system, user_message, tool_name, tool_schema, max_tokens)
    else:
        result, usage = _anthropic_call(model, system, user_message, tool_name, tool_schema, max_tokens)

    meta = {
        "model": model,
        "provider": p,
        "latency_s": round(time.time() - t0, 3),
        "input_tokens": usage.get("input", 0),
        "output_tokens": usage.get("output", 0),
    }
    return result, meta


# ── Groq backend ───────────────────────────────────────────────────────────────

def _groq_call(model, system, user_message, tool_name, tool_schema, max_tokens):
    from groq import Groq, BadRequestError
    client = Groq()

    kwargs = dict(
        model=model,
        max_tokens=min(max_tokens, 8000),
        temperature=0,
        messages=[
            {"role": "system", "content": system},
            {"role": "user",   "content": user_message},
        ],
        tools=[{
            "type": "function",
            "function": {
                "name": tool_name,
                "description": tool_schema.get("description", ""),
                "parameters": tool_schema.get("input_schema", tool_schema),
            }
        }],
        tool_choice={"type": "function", "function": {"name": tool_name}},
    )

    try:
        response = client.chat.completions.create(**kwargs)
        msg = response.choices[0].message
        tool_calls = msg.tool_calls or []
        if not tool_calls:
            raise ValueError(f"Groq returned no tool call for '{tool_name}'")
        raw = tool_calls[0].function.arguments
        result = json.loads(raw)
        usage = {
            "input":  response.usage.prompt_tokens if response.usage else 0,
            "output": response.usage.completion_tokens if response.usage else 0,
        }
        return result, usage

    except BadRequestError as e:
        # Groq returns partial JSON in failed_generation — try to salvage it
        body = e.body if hasattr(e, "body") and isinstance(e.body, dict) else {}
        raw = (body.get("error") or {}).get("failed_generation", "")
        # Strip leading function tag if present: <function=name> {...}
        if raw and "{" in raw:
            raw = raw[raw.index("{"):]
            # Truncate at last valid closing brace
            depth, end = 0, 0
            for i, ch in enumerate(raw):
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        end = i + 1
                        break
            raw = raw[:end] if end else raw
            try:
                result = json.loads(raw)
                return result, {"input": 0, "output": 0}
            except json.JSONDecodeError:
                pass
        raise


# ── Anthropic backend ──────────────────────────────────────────────────────────

def _anthropic_call(model, system, user_message, tool_name, tool_schema, max_tokens):
    import anthropic
    client = anthropic.Anthropic()

    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        temperature=0,
        system=system,
        tools=[{
            "name": tool_name,
            "description": tool_schema.get("description", ""),
            "input_schema": tool_schema.get("input_schema", tool_schema),
        }],
        tool_choice={"type": "tool", "name": tool_name},
        messages=[{"role": "user", "content": user_message}],
    )

    tool_block = next(b for b in response.content if b.type == "tool_use")
    result = tool_block.input
    usage = {
        "input":  response.usage.input_tokens,
        "output": response.usage.output_tokens,
    }
    return result, usage


def provider_info() -> dict:
    p = _resolve_provider()
    return {
        "provider": p,
        "simple_model":  model_for("simple"),
        "complex_model": model_for("complex"),
        "free": p == "groq",
    }
