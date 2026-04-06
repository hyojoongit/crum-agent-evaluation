"""Screen task generation using GPT vision"""

import json
from openai import OpenAI
from agent.core.rate_limit import handle_rate_limit
from agent.thinking.output import ThinkingOutput, console


@handle_rate_limit(max_retries=3)
def _generate_screen_task_with_gpt(global_task, screenshot_base64, history, api_key, model, image_detail):
    """Internal GPT call with rate limit handling."""
    client = OpenAI(api_key=api_key)
    
    # Format history
    history_text = ""
    if history:
        recent_history = history[-3:]  # Last 3 steps
        for h in recent_history:
            history_text += f"Step {h['step']}: {h['action']} → {h['target']}"
            if h.get('value'):
                history_text += f" ({h['value']})"
            history_text += f" - {'✓' if h['success'] else '✗'}\n"
    
    prompt = f"""Analyze this screenshot to determine the next action for task completion.

**Global Task:** {global_task}

**Recent History:**
{history_text if history_text else "No history yet - this is the first step"}

**Your Job:**
1. Analyze the current screen state
2. Determine what action to take next to progress toward the global task
3. If task is complete, set completed: true

**CRITICAL:**
- DO NOT repeat the same action if it already succeeded
- Login/sign-in pages are NOT the destination - they are gateways
- Only mark completed:true when you've reached the actual destination/goal

**Response Format (JSON only):**
{{
    "screen_task": "What to do on this screen",
    "reasoning": "Why this action will progress toward the goal",
    "completed": false
}}

Now analyze and respond with JSON only:"""
    
    messages = [
        {
            "role": "system",
            "content": "You are a web automation expert. Distinguish between intermediate pages (login) and actual destination pages. Respond with valid JSON only."
        },
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{screenshot_base64}",
                        "detail": image_detail
                    }
                }
            ]
        }
    ]
    
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=500,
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


def generate_screen_task(global_task, screenshot_base64, history, config):
    """
    Generate screen task from current screenshot.

    Returns dict with screen_task, reasoning, completed
    """
    try:
        result_text = _generate_screen_task_with_gpt(
            global_task, screenshot_base64, history,
            config.api.openai_key, config.api.model, config.vision.image_detail
        )

        # Debug: Print raw response
        console.print(f"   [dim]🔍 Raw GPT Response:[/dim]")
        console.print(f"   [dim]{result_text}[/dim]\n")

        # Extract JSON
        json_str = _extract_json(result_text)
        result = json.loads(json_str)

        if "screen_task" not in result:
            raise ValueError("Response missing screen_task")

        # Show output
        ThinkingOutput.thinking("Screen Task Generated", result['screen_task'])
        ThinkingOutput.thinking("Reasoning", result.get('reasoning', 'N/A'))

        if result.get('completed', False):
            console.print("[bold green]🎉 TASK COMPLETED![/bold green]\n")

        return result

    except Exception as e:
        ThinkingOutput.error(f"Failed to generate screen task: {e}")
        return {
            "screen_task": "abort",
            "reasoning": f"Error: {str(e)}",
            "completed": False,
            "error": str(e)
        }
