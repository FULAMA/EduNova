import threading

import pytest

from src.infrastructure.events.worker import run_worker


class FakeContainer:
    def __init__(self, stop_event):
        self.calls = 0
        self.stop_event = stop_event

    def dispatch_integration_events(self, limit):
        assert limit == 7
        self.calls += 1
        return 0


class StopAfterWait(threading.Event):
    def wait(self, timeout=None):
        assert timeout == 0.5
        self.set()
        return True


def test_worker_polls_until_graceful_stop():
    stop_event = StopAfterWait()
    container = FakeContainer(stop_event)
    run_worker(container, poll_interval_seconds=0.5, batch_size=7, stop_event=stop_event)
    assert container.calls == 1


@pytest.mark.parametrize("interval", [0, 0.09, 301])
def test_worker_rejects_unsafe_poll_interval(interval):
    with pytest.raises(ValueError, match="polling interval"):
        run_worker(FakeContainer(threading.Event()), poll_interval_seconds=interval)


@pytest.mark.parametrize("batch_size", [0, 1001])
def test_worker_rejects_unbounded_batch_size(batch_size):
    with pytest.raises(ValueError, match="batch size"):
        run_worker(FakeContainer(threading.Event()), batch_size=batch_size)
