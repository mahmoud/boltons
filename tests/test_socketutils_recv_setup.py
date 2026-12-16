import socket

import pytest

from boltons.socketutils import BufferedSocket, ConnectionClosed, Timeout


class TimeoutSetupSocket:
    def __init__(self, error):
        self.error = error
        self.recv_calls = 0

    def settimeout(self, timeout):
        if self.error is not None:
            raise self.error

    def recv(self, size):
        self.recv_calls += 1
        return b'def'


@pytest.mark.parametrize('error', [ValueError('invalid timeout'), OSError('closed'),
                                  socket.timeout('timeout')])
@pytest.mark.parametrize('operation', ['recv_size', 'peek', 'recv_close'])
def test_receive_setup_error_preserves_existing_buffer(error, operation):
    sock = TimeoutSetupSocket(error)
    buffered = BufferedSocket(sock, timeout=1.0)
    buffered.rbuf = b'abc'
    expected_error = Timeout if isinstance(error, socket.timeout) else type(error)

    with pytest.raises(expected_error):
        if operation == 'recv_close':
            buffered.recv_close(maxsize=5)
        else:
            getattr(buffered, operation)(5)

    assert buffered.getrecvbuffer() == b'abc'
    assert sock.recv_calls == 0

    sock.error = None
    assert buffered.recv_size(5) == b'abcde'
    assert buffered.getrecvbuffer() == b'f'
    assert sock.recv_calls == 1


@pytest.mark.skipif(not hasattr(socket, 'socketpair'), reason='requires socketpair')
def test_invalid_timeout_keeps_bytes_read_from_real_socket():
    reader, writer = socket.socketpair()
    with reader, writer:
        buffered = BufferedSocket(reader)
        writer.sendall(b'abc')
        assert buffered.peek(3) == b'abc'
        with pytest.raises(ValueError):
            buffered.recv_size(4, timeout=-1)
        assert buffered.getrecvbuffer() == b'abc'
        writer.sendall(b'd')
        assert buffered.recv_size(4) == b'abcd'


@pytest.mark.parametrize('error', [OSError('read failed'), socket.timeout('timeout'), None])
def test_receive_failure_after_progress_preserves_all_bytes(error):
    class FailingReadSocket(TimeoutSetupSocket):
        def recv(self, size):
            self.recv_calls += 1
            if self.recv_calls == 1:
                return b'de'
            if error is not None:
                raise error
            return b''

    sock = FailingReadSocket(None)
    buffered = BufferedSocket(sock, timeout=1.0)
    buffered.rbuf = b'abc'
    expected_error = (ConnectionClosed if error is None else
                      Timeout if isinstance(error, socket.timeout) else type(error))
    with pytest.raises(expected_error):
        buffered.recv_size(6)
    assert buffered.getrecvbuffer() == b'abcde'
