"""Verified frame preparation for offline replay tooling."""

from concurrent.futures import CancelledError

from . import config as c
from .runs import verify_recording
from .viewer import FrameArchive


def prepare_frames(path, start=None, end=None, cancel=None, progress=None):
    """Index verified tick frames in a session-local archive."""
    archive = FrameArchive()
    stride = max(1, ((end-start)+1198)//1199) if start is not None and end is not None else 1
    try:
        def capture(world):
            if cancel is not None and cancel.is_set():
                raise CancelledError()
            if progress is not None and world.tick % c.STEPS_PER_SEASON == 0:
                progress.put(world.tick)
            if start is None or world.tick >= start and ((world.tick-start) % stride == 0 or world.tick == end):
                archive.append(world.frame())

        verify_recording(path, visit=capture, stop=end)
        return archive
    except BaseException:
        archive.close()
        raise
