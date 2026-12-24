"""Cancel only the local process owned by a matching in-flight draft."""

from contextlib import contextmanager
from threading import Lock
from uuid import UUID

from config.config import WorkflowError

_lock = Lock()
_jobs = {}


def job_id(value):
    if value is None:
        return None
    try:
        if not isinstance(value, str) or str(UUID(value)) != value:
            raise ValueError
    except ValueError:
        raise WorkflowError("Invalid draft identifier.", 400) from None
    return value


@contextmanager
def track(identifier):
    if identifier is None:
        yield None
        return
    job = DraftJob()
    with _lock:
        if identifier in _jobs:
            raise WorkflowError("Draft already running.", 409)
        _jobs[identifier] = job
    try:
        yield job
    finally:
        with _lock:
            _jobs.pop(identifier, None)


class DraftJob:
    def __init__(self):
        self.process = None
        self.stopped = False

    def attach(self, process):
        with _lock:
            self.process = process
            if self.stopped:
                process.terminate()


def cancel(identifier):
    with _lock:
        job = _jobs.get(identifier)
        if job:
            job.stopped = True
            if job.process and job.process.poll() is None:
                job.process.terminate()
