"""Small, explicit scratch directories for the skill's offline tests.

Avoid tempfile.TemporaryDirectory/mkdtemp for fixtures that create nested files.
On Windows, some workspace sandboxes allow the random mkdtemp directory itself
but deny children created inside it. Path.mkdir on a normal workspace directory
works in that environment and still honors SKILL_TEST_TMPDIR for CI isolation.
"""
from pathlib import Path
from uuid import uuid4
import os
import shutil


class Scratch:
    def __init__(self):
        configured = os.environ.get("SKILL_TEST_TMPDIR")
        base = Path(configured) if configured else Path(__file__).resolve().parent.parent / ".test-work"
        base.mkdir(parents=True, exist_ok=True)
        self.path = base / ("run-" + uuid4().hex)
        self.path.mkdir()

    def cleanup(self):
        if self.path.exists():
            shutil.rmtree(self.path)
