"""Process-local structured events. Only fixed operation labels and numeric measurements."""
import json
import logging
from contextlib import contextmanager
from contextvars import ContextVar
from time import perf_counter

request_id = ContextVar("request_id", default=None)
workflow_id = ContextVar("workflow_id", default=None)
log = logging.getLogger("uvicorn.error.sqlatelier.telemetry")


def event(operation, elapsed, outcome, **measurements):
    log.info("%s", json.dumps({"operation": operation, "request_id": request_id.get(), "workflow_id": workflow_id.get(),
                               "elapsed_ms": round(elapsed * 1000, 3), "outcome": outcome,
                               **measurements}))


@contextmanager
def observe(operation):
    start = perf_counter()
    outcome = "interrupted"
    try:
        yield
        outcome = "ok"
    except TimeoutError:
        outcome = "timeout"
        raise
    except Exception:
        outcome = "error"
        raise
    finally:
        event(operation, perf_counter() - start, outcome)
