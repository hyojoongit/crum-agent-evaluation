"""Rate limit handling with exponential backoff"""

import time
import re
from functools import wraps


def extract_wait_time(error_message):
    """
    Extract wait time from rate limit error message.

    Args:
        error_message: Error message string

    Returns:
        float: Wait time in seconds (default 1.0 if not found)
    """
    # Try to extract from "try again in XXXms" or "Please wait Xs"
    patterns = [
        r'try again in (\d+)ms',
        r'try again in ([\d.]+)s',
        r'Please wait ([\d.]+)s',
        r'retry after (\d+)',
    ]

    for pattern in patterns:
        match = re.search(pattern, error_message, re.IGNORECASE)
        if match:
            value = float(match.group(1))
            # Convert ms to seconds if needed
            if 'ms' in pattern:
                value /= 1000.0
            return max(value, 0.1)  # Minimum 0.1s

    return 1.0  # Default wait time


def handle_rate_limit(max_retries=3, base_delay=1.0, throttle_delay=0.5):
    """
    Decorator to handle rate limit errors with exponential backoff and pre-emptive throttling.

    Args:
        max_retries: Maximum number of retries
        base_delay: Base delay in seconds for retries
        throttle_delay: Pre-emptive delay before each API call to avoid rate limits (default: 0.5s)

    Usage:
        @handle_rate_limit(max_retries=3, throttle_delay=1.0)
        def call_api():
            return client.chat.completions.create(...)
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Pre-emptive throttling to avoid rate limits
            if throttle_delay > 0:
                time.sleep(throttle_delay)

            retry_count = 0

            while retry_count <= max_retries:
                try:
                    return func(*args, **kwargs)

                except Exception as e:
                    error_str = str(e)

                    # Check if it's a rate limit error
                    is_rate_limit = (
                        'rate_limit' in error_str.lower() or
                        '429' in error_str or
                        'too many requests' in error_str.lower()
                    )

                    if is_rate_limit and retry_count < max_retries:
                        wait_time = extract_wait_time(error_str)

                        # Add exponential backoff
                        wait_time = wait_time * (2 ** retry_count)

                        print(f"   ⚠️  Rate limit hit. Waiting {wait_time:.1f}s before retry...")
                        time.sleep(wait_time)

                        retry_count += 1
                        continue

                    # Non-rate-limit error or max retries reached
                    raise

        return wrapper
    return decorator


class RateLimitHandler:
    """
    Context manager for handling rate limits.

    Usage:
        with RateLimitHandler(max_retries=3) as handler:
            result = handler.call(lambda: api_function())
    """

    def __init__(self, max_retries=3, base_delay=1.0):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.retry_count = 0

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        return False

    def call(self, func):
        """Call function with rate limit handling."""
        self.retry_count = 0

        while self.retry_count <= self.max_retries:
            try:
                return func()

            except Exception as e:
                error_str = str(e)

                is_rate_limit = (
                    'rate_limit' in error_str.lower() or
                    '429' in error_str or
                    'too many requests' in error_str.lower()
                )

                if is_rate_limit and self.retry_count < self.max_retries:
                    wait_time = extract_wait_time(error_str)
                    wait_time = wait_time * (2 ** self.retry_count)

                    print(f"   ⚠️  Rate limit hit. Waiting {wait_time:.1f}s before retry...")
                    time.sleep(wait_time)

                    self.retry_count += 1
                    continue

                raise
