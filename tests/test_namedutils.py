from pickle import loads, dumps

import pytest

from boltons.namedutils import namedlist, namedtuple

Point = namedtuple('Point', 'x, y', rename=True)
MutablePoint = namedlist('MutablePoint', 'x, y', rename=True)


def test_namedlist():
    p = MutablePoint(x=10, y=20)

    assert p == [10, 20]
    p[0] = 11
    assert p == [11, 20]
    p.x = 12
    assert p == [12, 20]


def test_namedlist_pickle():
    p = MutablePoint(x=10, y=20)
    assert p == loads(dumps(p))


def test_namedlist_recursive_repr():
    record = MutablePoint(None, 2)
    record.x = record
    assert repr(record) == 'MutablePoint(x=..., y=2)'


def test_namedlist_mutually_recursive_repr():
    first = MutablePoint(None, 1)
    second = MutablePoint(first, 2)
    first.x = second
    assert repr(first) == 'MutablePoint(x=MutablePoint(x=..., y=2), y=1)'
    assert repr(second) == 'MutablePoint(x=MutablePoint(x=..., y=1), y=2)'


def test_namedlist_repr_shared_nonrecursive_value():
    child = MutablePoint(1, 2)
    parent = MutablePoint(child, child)
    expected = 'MutablePoint(x=MutablePoint(x=1, y=2), y=MutablePoint(x=1, y=2))'
    assert repr(parent) == expected
    assert repr(parent) == expected


def test_namedlist_repr_recovers_after_error():
    class Unprintable:
        def __repr__(self):
            raise ValueError('cannot represent field')

    record = MutablePoint(Unprintable(), 2)
    with pytest.raises(ValueError, match='cannot represent field'):
        repr(record)
    record.x = record
    assert repr(record) == 'MutablePoint(x=..., y=2)'


def test_namedtuple_pickle():
    p = Point(x=10, y=20)
    assert p == loads(dumps(p))


@pytest.mark.parametrize("factory", [namedtuple, namedlist])
def test_empty_field_name_raises_value_error(factory):
    # `all()` is True for the empty string, so an empty name used to pass both
    # ValueError checks and reach `name[0].isdigit()`, raising IndexError.
    with pytest.raises(ValueError):
        factory('Point', ['x', ''])


@pytest.mark.parametrize("factory", [namedtuple, namedlist])
def test_empty_type_name_raises_value_error(factory):
    with pytest.raises(ValueError):
        factory('', ['x', 'y'])


@pytest.mark.parametrize("factory", [namedtuple, namedlist])
def test_invalid_character_still_raises_value_error(factory):
    with pytest.raises(ValueError):
        factory('Point', ['x', 'y-z'])


@pytest.mark.parametrize("factory", [namedtuple, namedlist])
def test_non_identifier_alnum_name(factory):
    # '²' passes str.isalnum() but is not valid in a Python identifier
    with pytest.raises(ValueError):
        factory('T', ['value\u00b2'])
    assert factory('T', ['value\u00b2', 'b'], rename=True)._fields == ('_0', 'b')
