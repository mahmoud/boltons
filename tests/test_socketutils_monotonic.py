from types import SimpleNamespace

import pytest

from boltons import socketutils


class ClockedSocket:
    def __init__(self, clock):
        self.clock = clock
        self.timeouts = []
        self.parts = iter([b'a', b'b\n'])

    def settimeout(self, timeout):
        self.timeouts.append(timeout)

    def recv(self, size):
        self.clock.elapsed += 0.25
        return next(self.parts)

    def send(self, data):
        self.clock.elapsed += 0.25
        return 1


@pytest.mark.parametrize('wall_jump', [-3600, 3600])
@pytest.mark.parametrize('operation', ['recv_size', 'recv_until', 'send'])
def test_timeout_budget_ignores_wall_clock_changes(monkeypatch, wall_jump, operation):
    clock = SimpleNamespace(elapsed=0.0)
    clocks = SimpleNamespace(
        monotonic=lambda: 100.0 + clock.elapsed,
        time=lambda: 100.0 + clock.elapsed + (wall_jump if clock.elapsed else 0),
    )
    monkeypatch.setattr(socketutils, 'time', clocks)
    sock = ClockedSocket(clock)
    buffered = socketutils.BufferedSocket(sock, timeout=1.0)

    if operation == 'recv_size':
        assert buffered.recv_size(3) == b'ab\n'
    elif operation == 'recv_until':
        assert buffered.recv_until(b'\n') == b'ab'
    else:
        assert buffered.send(b'ab') == 2

    assert sock.timeouts[:2] == [1.0, 0.75]
    assert all(0 < timeout <= 1.0 for timeout in sock.timeouts)


@pytest.mark.parametrize('operation', ['recv_size', 'recv_until', 'send'])
def test_timeout_still_expires_on_monotonic_elapsed_time(monkeypatch, operation):
    clock = SimpleNamespace(elapsed=0.0)
    clocks = SimpleNamespace(
        monotonic=lambda: 100.0 + clock.elapsed,
        time=lambda: 100.0 + clock.elapsed,
    )
    monkeypatch.setattr(socketutils, 'time', clocks)
    sock = ClockedSocket(clock)
    buffered = socketutils.BufferedSocket(sock, timeout=0.125)

    with pytest.raises(socketutils.Timeout):
        if operation == 'recv_size':
            buffered.recv_size(3)
        elif operation == 'recv_until':
            buffered.recv_until(b'\n')
        else:
            buffered.send(b'ab')

    if operation == 'send':
        assert buffered.getsendbuffer() == b'b'
    else:
        assert buffered.getrecvbuffer() == b'a'
