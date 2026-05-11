"""
backend/services/job_handlers/
==============================

Side-effect import target. Loading this package causes every job-queue
handler in this directory to register itself with the global
JOB_HANDLERS registry (services/job_queue.py).

Import this once at app startup (see backend/main.py @app.on_event("startup"))
BEFORE launching the worker so handlers are registered when the worker
starts dequeuing.

To add a new handler:
  1. Drop a module here that calls @register_handler("...").
  2. Add `from . import your_new_module` below.
"""

from . import prepare_company_contacts  # noqa: F401 — registers handler at import
from . import diff_saved_search  # noqa: F401 — registers handler at import
from . import run_post_voice_tasks  # noqa: F401 — registers handler at import

__all__ = ["prepare_company_contacts", "diff_saved_search", "run_post_voice_tasks"]
