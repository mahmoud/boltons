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


@pytest.mark.parametrize("factory", [namedtuple, namedlist])
@pytest.mark.parametrize("typename", [
    'OrderedDict', '_tuple', '_list', 'tuple', 'map', 'zip',
    'TypeError', 'ValueError', 'Record',
])
def test_type_name_does_not_shadow_method_helpers(factory, typename):
    record_type = factory(typename, 'x y')
    record = record_type(1, 2)

    assert record_type.__name__ == typename
    assert record.x == 1
    assert record.y == 2
    assert record._asdict() == {'x': 1, 'y': 2}
    assert repr(record) == '{}(x=1, y=2)'.format(typename)
    assert record.__getnewargs__() == (1, 2)
    assert record_type._make([3, 4]) == record_type(3, 4)
    assert record._replace(x=3) == record_type(3, 2)
    assert record.x == 1
    with pytest.raises(ValueError, match='unexpected field names'):
        record._replace(missing=3)
    with pytest.raises(TypeError):
        record_type._make([1])
