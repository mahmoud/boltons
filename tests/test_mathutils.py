import base64
import copy
import math
import pickle

import pytest
from pytest import raises
from boltons.mathutils import clamp, ceil, floor, Bits

INF, NAN = float('inf'), float('nan')

OPTIONS = [1618, 1378, 166, 1521, 2347, 2016, 879, 2123,
           269.3, 1230, 66, 425.2, 250, 2399, 2314, 439,
           247, 208, 379, 1861]
OPTIONS_SORTED = sorted(OPTIONS)
OUT_OF_RANGE_LOWER = 60
OUT_OF_RANGE_UPPER = 2500
VALID_LOWER = 247
VALID_UPPER = 2314
VALID_BETWEEN = 248.5

def test_clamp_examples():
    """some examples for clamp()"""
    assert 0 == clamp(0, 0, 1) == clamp(-1, 0, 1)
    assert 0 == clamp(-1, lower=0)
    assert 1 == clamp(1, 0, 1) == clamp(5, 0, 1)
    assert 1 == clamp(5, upper=1)
    assert 0.5 == clamp(7, upper=0.5)
    assert 1 == clamp(7.7, upper=1)

def test_clamp_transparent():
    """clamp(x) should equal x because both limits are omitted"""
    assert clamp(0) == 0
    assert clamp(1) == 1
    assert clamp(10**100) == 10**100
    assert clamp(INF) == INF
    assert clamp(-INF) == -INF
    assert math.isnan(clamp(NAN))


def test_ceil_basic():
    assert ceil(VALID_LOWER, OPTIONS) == VALID_LOWER
    assert ceil(VALID_UPPER, OPTIONS) == VALID_UPPER
    assert ceil(VALID_BETWEEN, OPTIONS) == 250


def test_ceil_sorted():
    assert ceil(VALID_LOWER, OPTIONS) == ceil(VALID_LOWER, OPTIONS_SORTED)
    assert ceil(VALID_UPPER, OPTIONS) == ceil(VALID_UPPER, OPTIONS_SORTED)
    assert ceil(VALID_BETWEEN, OPTIONS) == ceil(VALID_BETWEEN, OPTIONS_SORTED)


def test_ceil_oor_lower():
    assert min(OPTIONS) == ceil(OUT_OF_RANGE_LOWER, OPTIONS)


def test_ceil_oor_upper():
    with raises(ValueError):
        ceil(OUT_OF_RANGE_UPPER, OPTIONS)


def test_floor_basic():
    assert floor(VALID_LOWER, OPTIONS) == VALID_LOWER
    assert floor(VALID_UPPER, OPTIONS) == VALID_UPPER
    assert floor(VALID_LOWER, OPTIONS) == 247


def test_floor_sorted():
    assert floor(VALID_LOWER, OPTIONS) == floor(VALID_LOWER, OPTIONS_SORTED)
    assert floor(VALID_UPPER, OPTIONS) == floor(VALID_UPPER, OPTIONS_SORTED)
    assert floor(VALID_BETWEEN, OPTIONS) == floor(VALID_BETWEEN, OPTIONS_SORTED)


def test_floor_oor_upper():
    assert max(OPTIONS) == floor(OUT_OF_RANGE_UPPER, OPTIONS)


def test_floor_oor_lower():
    with raises(ValueError):
        floor(OUT_OF_RANGE_LOWER, OPTIONS)


def test_bits():
    def chk(a, b):
        assert a == b, a
    chk(Bits('10')[:1], Bits('1'))
    chk(Bits('10')[1:], Bits('0'))
    chk(Bits('10')[0], True)
    chk(Bits('10')[1], False)
    chk(Bits('0000100')[4], True)
    chk(Bits('10')[-1], False)
    chk(Bits('10')[-2], True)
    chk(Bits('0000100')[-3], True)
    with raises(IndexError):
        Bits('10')[-3]
    chk(Bits('10').as_list(), [True, False])
    chk(Bits('10').as_int(), 2)
    chk(Bits('10').as_bin(), '10')
    chk(Bits('1111').as_hex(), '0F')
    chk(Bits('10'), Bits([True, False]))
    chk(Bits('10'), Bits(2))
    chk(Bits('01') | Bits('10'), Bits('11'))
    chk(Bits('01') & Bits('10'), Bits('00'))
    chk(Bits('11') >> 1, Bits('1'))
    chk(Bits('1') << 1, Bits('10'))
    assert Bits('0') != Bits('00')
    # test roundtrip as_/from_hex
    chk(Bits.from_hex(Bits('10101010').as_hex()),
        Bits('10101010'))
    # test roundtrip as_/from_bytes
    chk(
        Bits.from_bytes(Bits('10101010').as_bytes()),
        Bits('10101010'))
    # pile of roundtripping
    chk(Bits.from_int(
            Bits.from_bin(
                Bits.from_list(
                    Bits('101').as_list()
                ).as_bin()
            ).as_int()
        ),
        Bits('101'))


def test_bits_len_bound():
    # The largest value representable in n bits is 2 ** n - 1, so 2 ** n must
    # be rejected rather than silently producing an over-long Bits.
    # Largest value that fits is accepted and round-trips.
    assert Bits(3, 2).as_bin() == '11'
    # 2 ** len_ does not fit in len_ bits and must raise.
    with raises(ValueError):
        Bits(4, 2)
    with raises(ValueError):
        Bits(1, 0)


def test_empty_bits_conversions():
    for bits in (Bits(''), Bits([]), Bits('101')[:0], Bits(0, 0)):
        assert len(bits) == 0
        assert bits.as_bin() == ''
        assert bits.as_list() == []
        assert bits.as_hex() == ''
        assert bits.as_bytes() == b''
        assert Bits.from_bin(bits.as_bin()) == bits
        assert Bits.from_hex(bits.as_hex()) == bits
        assert Bits.from_bytes(bits.as_bytes()) == bits


def test_empty_bits_rejects_non_hex_inputs():
    for value in (None, 0, False):
        with raises(AttributeError):
            Bits.from_hex(value)


def test_bits_negative_len():
    with raises(ValueError):
        Bits(0, -1)


def test_bits_rshift_past_width():
    shifted = Bits('101') >> 4
    assert len(shifted) == 0
    assert shifted.as_bin() == ''
    assert Bits('101') >> 1 == Bits('10')


def test_bits_immutable():
    # assigning to Bits.val used to be allowed, changing the hash of an
    # object already stored in a set (issue #870)
    import pytest

    bits = Bits.from_int(0)
    with pytest.raises(AttributeError):
        bits.val = 1
    with pytest.raises(AttributeError):
        bits.len = 8

    members = {bits}
    assert bits in members


# Pickles produced by the pre-2.3 Bits class, which used ``__slots__ = ('val',
# 'len')`` and therefore stored the public names. Fixtures generated from the
# base commit (d31d821) with pickle protocols 2-5.
_OLD_BITS_PICKLES = {
    2: 'gAJjYm9sdG9ucy5tYXRodXRpbHMKQml0cwpxACmBcQFOfXECKFgDAAAAdmFscQNLA1gDAAAAbGVucQRLCHWGcQViLg==',
    3: 'gANjYm9sdG9ucy5tYXRodXRpbHMKQml0cwpxACmBcQFOfXECKFgDAAAAdmFscQNLA1gDAAAAbGVucQRLCHWGcQViLg==',
    4: 'gASVOQAAAAAAAACMEWJvbHRvbnMubWF0aHV0aWxzlIwEQml0c5STlCmBlE59lCiMA3ZhbJRLA4wDbGVulEsIdYaUYi4=',
    5: 'gAWVOQAAAAAAAACMEWJvbHRvbnMubWF0aHV0aWxzlIwEQml0c5STlCmBlE59lCiMA3ZhbJRLA4wDbGVulEsIdYaUYi4=',
}


@pytest.mark.parametrize('protocol', sorted(_OLD_BITS_PICKLES))
def test_bits_unpickles_pre_immutable_pickles(protocol):
    data = base64.b64decode(_OLD_BITS_PICKLES[protocol])
    bits = pickle.loads(data)
    assert bits.val == 3
    assert bits.len == 8
    assert bits.as_bin() == '00000011'
    # the restored object behaves like a normal Bits
    assert Bits('00000011') == bits
    assert {bits: 'x'}[Bits('00000011')] == 'x'



class TaggedBits(Bits):
    """A Bits subclass with an instance dict, for the pickle state test."""



def test_bits_subclass_state_survives_copy_and_pickle():
    # A subclass instance carries an instance dict alongside the slots, so the
    # pickle state is a (dict_state, slot_state) pair and both halves have to
    # be restored.
    bits = TaggedBits('00000011')
    bits.label = 'sample'

    copied = copy.copy(bits)
    assert isinstance(copied, TaggedBits)
    assert copied.__dict__ == {'label': 'sample'}
    assert (copied.val, copied.len) == (3, 8)

    for protocol in (2, 5):
        restored = pickle.loads(pickle.dumps(bits, protocol=protocol))
        assert isinstance(restored, TaggedBits)
        assert restored.__dict__ == {'label': 'sample'}
        assert (restored.val, restored.len) == (3, 8)
