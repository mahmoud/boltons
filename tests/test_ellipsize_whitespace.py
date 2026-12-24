import pytest

from boltons.strutils import ellipsize


@pytest.mark.parametrize('whitespace', [' ', '\t', '\n', '\r\n', '\u00a0', '\u2003'])
@pytest.mark.parametrize('ellipsis', ['…', '...'])
def test_ellipsize_whitespace_boundary(whitespace, ellipsis):
    text = 'hello' + whitespace + 'world again'
    result = ellipsize(text, 10, ellipsis=ellipsis)
    assert result == 'hello' + ellipsis
    assert len(result) <= 10


def test_ellipsize_retains_first_word_hard_cut():
    assert ellipsize('longfirstword\tsecond', 6) == 'longf…'
