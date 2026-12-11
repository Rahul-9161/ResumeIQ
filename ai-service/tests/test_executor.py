"""
Tests for app.core.executor.run_in_thread.

Verifies:
- Positional argument passing (*args)
- Keyword argument passing (**kwargs)
- Mixed positional and keyword arguments
- Proper exception propagation out of the worker thread
- Concurrent execution across multiple threads in the pool
"""

import asyncio
import time
import pytest

from app.core.executor import run_in_thread


# ---------------------------------------------------------------------------
# Test helpers
# ---------------------------------------------------------------------------

def _add(a: int, b: int) -> int:
    return a + b


def _format_greeting(name: str, greeting: str = "Hello", punctuation: str = "!") -> str:
    return f"{greeting}, {name}{punctuation}"


def _failing_function(message: str) -> None:
    raise ValueError(message)


def _timed_worker(delay: float) -> float:
    time.sleep(delay)
    return delay


# ---------------------------------------------------------------------------
# Test cases
# ---------------------------------------------------------------------------

class TestRunInThread:
    @pytest.mark.asyncio
    async def test_positional_arguments(self):
        result = await run_in_thread(_add, 3, 7)
        assert result == 10

    @pytest.mark.asyncio
    async def test_keyword_arguments(self):
        result = await run_in_thread(
            _format_greeting,
            name="Alice",
            greeting="Hi",
            punctuation=".",
        )
        assert result == "Hi, Alice."

    @pytest.mark.asyncio
    async def test_mixed_positional_and_keyword_arguments(self):
        result = await run_in_thread(
            _format_greeting,
            "Bob",
            greeting="Welcome",
            punctuation="!!!",
        )
        assert result == "Welcome, Bob!!!"

    @pytest.mark.asyncio
    async def test_default_keyword_arguments(self):
        result = await run_in_thread(_format_greeting, "Charlie")
        assert result == "Hello, Charlie!"

    @pytest.mark.asyncio
    async def test_exception_propagation(self):
        with pytest.raises(ValueError, match="computation failed"):
            await run_in_thread(_failing_function, "computation failed")

    @pytest.mark.asyncio
    async def test_concurrent_execution(self):
        """Four 0.05s tasks executed concurrently should finish in well under 0.2s."""
        start = time.perf_counter()
        results = await asyncio.gather(
            run_in_thread(_timed_worker, 0.05),
            run_in_thread(_timed_worker, 0.05),
            run_in_thread(_timed_worker, 0.05),
            run_in_thread(_timed_worker, 0.05),
        )
        elapsed = time.perf_counter() - start
        assert results == [0.05, 0.05, 0.05, 0.05]
        # Concurrently in 4 workers, total time should be under 0.15s
        assert elapsed < 0.18
