"""Action inference from screen tasks"""

import json
from openai import OpenAI
from agent.core.rate_limit import handle_rate_limit
from agent.thinking.output import ThinkingOutput, console


@handle_rate_limit(max_retries=3)
def _infer_action_with_gpt(screen_task, api_key, model):
    """Internal GPT call with rate limit handling."""
    client = OpenAI(api_key=api_key)
    
    prompt = f"""Analyze this screen task and determine the NEXT SINGLE ACTION to take.

**Screen Task:** {screen_task}

**IMPORTANT:** Return only ONE action at a time. The agent will execute actions sequentially.

**Available Actions:**
- click: Click on an element (e.g., button, link)
- type: Type known text into an input field (ONLY if you know the exact value)
- press_key: Press a keyboard key (Enter, Tab, etc.)
- scroll: Scroll the page
- wait: Wait for page to load
- request_input: Request user input for unknown/sensitive values (passwords, usernames, etc.)
  * Use this when you need the user to provide a value
  * Set "value" to describe what's needed (e.g., "password", "username", "email")
- abort: Cannot proceed

**Response Format (JSON only - ONE action):**

Example 1 - Click:
{{
    "action_type": "click",
    "target": "search button",
    "value": null,
    "reasoning": "Need to click search button"
}}

Example 2 - Type (when you know the value):
{{
    "action_type": "type",
    "target": "search box",
    "value": "artificial intelligence",
    "reasoning": "Need to enter search query"
}}

Example 3 - Request Input (for credentials/unknown values):
{{
    "action_type": "request_input",
    "target": "password field",
    "value": "password",
    "reasoning": "Need user to provide their password"
}}

IMPORTANT:
- For type: ONLY use if you know the exact text to type
- For request_input: Use for passwords, usernames, or any unknown user data
- Set "value" to describe what input is needed

Do NOT return an array of actions. Return ONLY ONE action object.

Now analyze and respond with JSON only:"""
    
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a UI automation action parser. Respond with valid JSON only."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=300,
        temperature=0.1
    )
    
    return response.choices[0].message.content.strip()


def _extract_json(text):
    """Extract first valid JSON object from text."""
    # Remove markdown code blocks
    for marker in ["```json", "```"]:
        text = text.replace(marker, "")
    text = text.strip()

    # Try to find JSON object boundaries
    start = text.find('{')
    if start == -1:
        raise ValueError("No JSON object found in response")

    # Find matching closing brace
    brace_count = 0
    end = start
    for i in range(start, len(text)):
        if text[i] == '{':
            brace_count += 1
        elif text[i] == '}':
            brace_count -= 1
            if brace_count == 0:
                end = i + 1
                break

    if brace_count != 0:
        raise ValueError("Unbalanced braces in JSON")

    json_str = text[start:end]
    return json_str


def infer_action(screen_task, config):
    """
    Infer executable action from screen task.

    Returns dict with action_type, target, value, reasoning
    """
    ThinkingOutput.thinking("Analyzing Screen Task", screen_task)

    try:
        result_text = _infer_action_with_gpt(screen_task, config.api.openai_key, config.api.model)

        # Debug: Print raw response
        console.print(f"   [dim]🔍 Raw GPT Response:[/dim]")
        console.print(f"   [dim]{result_text}[/dim]\n")

        # Extract JSON
        json_str = _extract_json(result_text)
        result = json.loads(json_str)

        # Handle case where GPT returns an actions array instead of single action
        if "actions" in result and isinstance(result["actions"], list):
            console.print("[yellow]⚠️  GPT returned multiple actions. Using first action only.[/yellow]\n")
            result = result["actions"][0]

        # Validate required fields
        if "action_type" not in result:
            raise ValueError(f"Response missing 'action_type' field. Received: {list(result.keys())}")

        # Some actions don't require a target (wait, scroll, abort)
        actions_without_target = ['wait', 'scroll', 'abort']
        if result['action_type'] not in actions_without_target and "target" not in result:
            raise ValueError(f"Action '{result['action_type']}' requires 'target' field. Received: {list(result.keys())}")

        # Set default target for actions that don't need one
        if "target" not in result:
            result["target"] = None

        # Show output
        ThinkingOutput.action(
            result['action_type'],
            result.get('target', 'N/A'),
            result.get('value')
        )
        ThinkingOutput.thinking("Action Reasoning", result.get('reasoning', 'N/A'))

        return result

    except Exception as e:
        ThinkingOutput.error(f"Failed to infer action: {e}")
        return {
            "action_type": "abort",
            "target": None,
            "value": None,
            "reasoning": f"Error: {str(e)}",
            "error": str(e)
        }
