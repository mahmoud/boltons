from types import SimpleNamespace

import pytest

from boltons import socketutils


class CompletingSocket:
    def __init__(self, clock, counts):
        self.clock = clock
        self.counts = iter(counts)
        self.timeouts = []
        self.calls = []

    def settimeout(self, timeout):
        self.timeouts.append(timeout)

    def send(self, data):
        self.calls.append(data)
        count = next(self.counts)
        # Simulate being descheduled after the final successful socket send.
        self.clock.now += 2.0 if count == len(data) else 0.25
        return count


@pytest.mark.parametrize('counts', [[4], [1, 3]])
@pytest.mark.parametrize('operation', ['send', 'sendall', 'flush'])
def test_completed_send_does_not_raise_late_timeout(monkeypatch, counts, operation):
    clock = SimpleNamespace(now=100.0)
    monkeypatch.setattr(socketutils, 'time', SimpleNamespace(
        time=lambda: clock.now, monotonic=lambda: clock.now))
    sock = CompletingSocket(clock, counts)
    buffered = socketutils.BufferedSocket(sock, timeout=1.0)
    buffered.buffer(b'ab')
    if operation == 'flush':
        buffered.buffer(b'cd')
        assert buffered.flush() is None
    else:
        assert getattr(buffered, operation)(b'cd') == 4
    assert buffered.getsendbuffer() == b''
    assert len(sock.calls) == len(counts)
    assert len(sock.timeouts) == len(counts)


def test_partial_send_timeout_preserves_remaining_data(monkeypatch):
    clock = SimpleNamespace(now=100.0)
    monkeypatch.setattr(socketutils, 'time', SimpleNamespace(
        time=lambda: clock.now, monotonic=lambda: clock.now))
    sock = CompletingSocket(clock, [1])
    buffered = socketutils.BufferedSocket(sock, timeout=0.125)
    with pytest.raises(socketutils.Timeout):
        buffered.send(b'abcd')
    assert buffered.getsendbuffer() == b'bcd'
    assert sock.calls == [b'abcd']
