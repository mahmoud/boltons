import pytest

from boltons.mathutils import Bits


@pytest.mark.parametrize('left,right,expected', [
    ('0011', '0101', '0110'),
    ('0011', '1', '0010'),
    ('', '', ''),
])
def test_bits_xor_preserves_width(left, right, expected):
    a, b = Bits(left), Bits(right)
    assert a ^ b == Bits(expected)
    assert a ^ b == b ^ a
    assert (a ^ b) ^ b == Bits(a.val, max(len(a), len(b)))
    assert a == Bits(left)


@pytest.mark.parametrize('value,expected', [
    ('0011', '1100'), ('0', '1'), ('1', '0'), ('', ''),
])
def test_bits_invert_preserves_width(value, expected):
    bits = Bits(value)
    assert ~bits == Bits(expected)
    assert ~~bits == bits
    assert (bits & ~bits).val == 0


def test_bits_xor_rejects_other_types():
    assert Bits('1').__xor__(1) is NotImplemented
    with pytest.raises(TypeError):
        Bits('1') ^ 1
