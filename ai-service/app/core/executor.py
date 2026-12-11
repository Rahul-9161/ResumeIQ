"""
Shared ThreadPoolExecutor for offloading CPU-bound synchronous work.

Architectural decision: ThreadPoolExecutor vs ProcessPoolExecutor
-----------------------------------------------------------------
We use ThreadPoolExecutor (not ProcessPoolExecutor) for two reasons:

1. The sentence-transformer model is ~90 MB.  ProcessPoolExecutor would
   fork/spawn a new process per call, duplicating the model in memory and
   paying the full serialisation round-trip cost on every request.

2. PyTorch releases the GIL during BLAS/LAPACK matrix operations (the
   computationally heavy part of model.encode()), so multiple threads CAN
   run inference in parallel without Python-level GIL contention.

   For CPU-only NumPy/regex work (ATS scoring, resume parsing) the GIL is
   still held, but those operations are fast enough that thread-level
   parallelism is sufficient.

Thread count
------------
Defaults to EXECUTOR_MAX_WORKERS from settings (default = 4).  This should
be tuned to match the number of CPU cores available to the container.  Too
many threads will thrash the CPU; too few will queue up requests under load.

Lifecycle
---------
The executor is created once at module-import time and reused for the entire
lifetime of the process.  It is NOT shut down on SIGTERM — Python's atexit
handler will drain the queue and join threads cleanly.
"""

import asyncio
import functools
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, TypeVar

from app.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T")

_executor = ThreadPoolExecutor(
    max_workers=settings.EXECUTOR_MAX_WORKERS,
    thread_name_prefix="resumeiq-worker",
)

logger.debug(
    "ThreadPoolExecutor created: max_workers=%d", settings.EXECUTOR_MAX_WORKERS
)


async def run_in_thread(fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    """
    Run a synchronous callable in the shared executor and await the result.

    Supports multiple positional (*args) and keyword (**kwargs) arguments.
    Uses functools.partial when keyword arguments or complex bindings are supplied.

    Usage::

        result = await run_in_thread(SomeService.blocking_method, arg1, key=val)

    Why not loop.run_in_executor(None, ...)?
    -----------------------------------------
    Passing None uses the event-loop's default executor, which is a
    ThreadPoolExecutor with an OS-dependent worker count and no reuse
    guarantees between requests.  Using our named, bounded executor gives
    us explicit control over concurrency and thread naming for observability.

    Error handling
    --------------
    Exceptions raised inside *fn* propagate naturally from the awaited
    future, so callers can catch them with normal try/except.
    """
    loop = asyncio.get_running_loop()
    if kwargs:
        call = functools.partial(fn, *args, **kwargs)
        return await loop.run_in_executor(_executor, call)
    return await loop.run_in_executor(_executor, fn, *args)
