import sys
import pytest

from boltons.dictutils import OMD, OneToOne, ManyToMany, FrozenDict, subdict, FrozenHashError
from boltons.dictutils import FastIterOrderedMultiDict
from boltons.urlutils import QueryParamDict


_ITEMSETS = [[],
             [('a', 1), ('b', 2), ('c', 3)],
             [('A', 'One'), ('A', 'One'), ('A', 'One')],
             [('Z', -1), ('Y', -2), ('Y', -2)],
             [('a', 1), ('b', 2), ('a', 3), ('c', 4)]]


@pytest.mark.parametrize("dict_type", [OMD, FastIterOrderedMultiDict])
def test_omd_repr_direct_cycle(dict_type):
    mapping = dict_type()
    mapping.add("self", mapping)
    expected = f"{dict_type.__name__}([('self', ...)])"
    assert repr(mapping) == expected
    assert str(mapping) == expected


@pytest.mark.parametrize("dict_type", [OMD, FastIterOrderedMultiDict])
def test_omd_repr_mutual_cycle(dict_type):
    first = dict_type()
    second = dict_type()
    first.add("next", second)
    second.add("next", first)
    name = dict_type.__name__
    assert repr(first) == f"{name}([('next', {name}([('next', ...)]))])"
    assert repr(second) == f"{name}([('next', {name}([('next', ...)]))])"


@pytest.mark.parametrize("dict_type", [OMD, FastIterOrderedMultiDict])
def test_omd_repr_cycle_through_list(dict_type):
    mapping = dict_type()
    mapping.add("items", [mapping])
    assert repr(mapping) == f"{dict_type.__name__}([('items', [...])])"


@pytest.mark.parametrize("dict_type", [OMD, FastIterOrderedMultiDict])
def test_omd_repr_shared_values_keep_duplicate_order(dict_type):
    child = dict_type([("value", 1)])
    parent = dict_type([("a", child), ("b", 2), ("a", child)])
    name = dict_type.__name__
    child_text = f"{name}([('value', 1)])"
    assert repr(parent) == f"{name}([('a', {child_text}), ('b', 2), ('a', {child_text})])"


@pytest.mark.parametrize("dict_type", [OMD, FastIterOrderedMultiDict])
def test_omd_repr_error_does_not_leave_guard_active(dict_type):
    class BrokenRepr:
        def __repr__(self):
            raise ValueError("child repr failed")

    mapping = dict_type([("bad", BrokenRepr())])
    with pytest.raises(ValueError, match="child repr failed"):
        repr(mapping)
    mapping.clear()
    mapping.add("good", 1)
    assert repr(mapping) == f"{dict_type.__name__}([('good', 1)])"


def test_dict_init():
    d = dict(_ITEMSETS[1])
    omd = OMD(d)

    assert omd['a'] == 1
    assert omd['b'] == 2
    assert omd['c'] == 3

    assert len(omd) == 3
    assert omd.getlist('a') == [1]
    assert omd == d


def test_todict():
    omd = OMD(_ITEMSETS[2])
    assert len(omd) == 1
    assert omd['A'] == 'One'

    d = omd.todict(multi=True)
    assert len(d) == 1
    assert d['A'] == ['One', 'One', 'One']

    flat = omd.todict()
    assert flat['A'] == 'One'

    for itemset in _ITEMSETS:
        omd = OMD(itemset)
        d = dict(itemset)

        flat = omd.todict()
        assert flat == d
    return


def test_eq():
    omd = OMD(_ITEMSETS[3])
    assert omd == omd
    assert not (omd != omd)

    omd2 = OMD(_ITEMSETS[3])
    assert omd == omd2
    assert omd2 == omd
    assert not (omd != omd2)

    d = dict(_ITEMSETS[3])
    assert d == omd
    omd3 = OMD(d)
    assert omd != omd3


def test_eq_with_dict():
    # OMD on the left dispatches to OMD.__eq__, which has to compare values
    # against a plain mapping, not just keys.
    omd = OMD([('a', 1), ('b', 2)])
    assert omd == {'a': 1, 'b': 2}
    assert not (omd != {'a': 1, 'b': 2})

    assert omd != {'a': 999, 'b': 2}
    assert not (omd == {'a': 999, 'b': 2})

    # same number of keys but a different key
    assert omd != {'a': 1, 'c': 2}


def test_copy():
    for itemset in _ITEMSETS:
        omd = OMD(itemset)
        omd_c = omd.copy()
        assert omd == omd_c
        if omd_c:
            omd_c.pop(itemset[0][0])
            assert omd != omd_c
    return


def test_omd_pickle():
    import pickle

    empty = OMD()
    pickled = pickle.dumps(empty)
    roundtripped = pickle.loads(pickled)
    assert roundtripped == empty

    nonempty = OMD([('a', 1), ('b', 2), ('b', 3)])

    roundtripped = pickle.loads(pickle.dumps(nonempty))
    assert roundtripped == nonempty
    assert roundtripped.getlist('b') == [2, 3]


def test_omd_copy_module():
    # copy.copy / copy.deepcopy must preserve multiple values per key. The
    # inherited dict __reduce_ex__ used to reapply a dictitems iterator after
    # __setstate__, collapsing each key down to a single value.
    import copy

    omd = OMD([('a', 1), ('a', 2), ('b', 3)])

    shallow = copy.copy(omd)
    assert shallow == omd
    assert shallow.getlist('a') == [1, 2]

    deep = copy.deepcopy(omd)
    assert deep == omd
    assert deep.getlist('a') == [1, 2]

    # deepcopy must not share mutable values with the original
    nested = OMD([('x', [1]), ('x', [2])])
    nested_copy = copy.deepcopy(nested)
    nested_copy.getlist('x')[0].append(99)
    assert nested.getlist('x') == [[1], [2]]



def test_clear():
    for itemset in _ITEMSETS:
        omd = OMD(itemset)
        omd.clear()
        assert len(omd) == 0
        assert not omd
        omd.clear()
        assert not omd
        omd['a'] = 22
        assert omd
        omd.clear()
        assert not omd


def test_types():
    from collections.abc import MutableMapping

    omd = OMD()
    assert isinstance(omd, dict)
    assert isinstance(omd, MutableMapping)


def test_multi_correctness():
    size = 100
    redun = 5

    _rng = range(size)
    _rng_redun = list(range(size//redun)) * redun
    _pairs = zip(_rng_redun, _rng)

    omd = OMD(_pairs)
    for multi in (True, False):
        vals = [x[1] for x in omd.iteritems(multi=multi)]
        strictly_ascending = all([x < y for x, y in zip(vals, vals[1:])])
        assert strictly_ascending
    return


def test_kv_consistency():
    for itemset in _ITEMSETS:
        omd = OMD(itemset)

        for multi in (True, False):
            items = omd.items(multi=multi)
            keys = omd.keys(multi=multi)
            values = omd.values(multi=multi)

            assert keys == [x[0] for x in items]
            assert values == [x[1] for x in items]
    return


def test_update_basic():
    omd = OMD(_ITEMSETS[1])
    omd2 = OMD({'a': 10})
    omd.update(omd2)
    assert omd['a'] == 10
    assert omd.getlist('a') == [10]

    omd2_c = omd2.copy()
    omd2_c.pop('a')
    assert omd2 != omd2_c


def test_update():
    for first, second in zip(_ITEMSETS, _ITEMSETS[1:]):
        omd1 = OMD(first)
        omd2 = OMD(second)
        ref1 = dict(first)
        ref2 = dict(second)

        omd1.update(omd2)
        ref1.update(ref2)
        assert omd1.todict() == ref1

        omd1_repr = repr(omd1)
        omd1.update(omd1)
        assert omd1_repr == repr(omd1)


def test_update_extend():
    for first, second in zip(_ITEMSETS, _ITEMSETS[1:] + [[]]):
        omd1 = OMD(first)
        omd2 = OMD(second)
        ref = dict(first)
        orig_keys = set(omd1)

        ref.update(second)
        omd1.update_extend(omd2)
        for k in omd2:
            assert len(omd1.getlist(k)) >= len(omd2.getlist(k))

        assert omd1.todict() == ref
        assert orig_keys <= set(omd1)


@pytest.mark.parametrize('cls', [OMD, QueryParamDict])
def test_update_extend_self(cls):
    # extending with itself appends every value, like any other multidict
    omd = cls([('a', 1), ('b', 2), ('a', 3)])
    items = omd.items(multi=True)
    omd.update_extend(omd)
    assert omd.items(multi=True) == items + items


def test_invert():
    for items in _ITEMSETS:
        omd = OMD(items)
        iomd = omd.inverted()
        # first, test all items made the jump
        assert len(omd.items(multi=True)) == len(iomd.items(multi=True))

        for val in omd.values():
            assert val in iomd  # all values present as keys


def test_poplast():
    for items in _ITEMSETS[1:]:
        omd = OMD(items)
        assert omd.poplast() == items[-1][-1]


def test_pop():
    omd = OMD()
    omd.add('even', 0)
    omd.add('odd', 1)
    omd.add('even', 2)

    assert omd.pop('odd') == 1
    assert omd.pop('odd', 99) == 99
    try:
        omd.pop('odd')
        assert False
    except KeyError:
        pass

    assert len(omd) == 1
    assert len(omd.items(multi=True)) == 2


def test_addlist():
    omd = OMD()
    omd.addlist('a', [1, 2, 3])
    omd.addlist('b', [4, 5])

    assert omd.keys() == ['a', 'b']
    assert len(list(omd.iteritems(multi=True))) == 5

    e_omd = OMD()
    e_omd.addlist('a', [])
    assert e_omd.keys() == []
    assert len(list(e_omd.iteritems(multi=True))) == 0


def test_addlist_iterator():
    # the docstring promises "tuples and other sequences and iterables work",
    # and a one-shot iterator used to leave the OMD internally inconsistent
    omd = OMD()
    omd.addlist('a', iter([1, 2, 3]))
    omd.addlist('b', (x for x in [4, 5]))

    assert omd.keys() == ['a', 'b']
    assert omd.getlist('a') == [1, 2, 3]
    assert omd.getlist('b') == [4, 5]
    assert omd.get('a') == 3
    assert len(list(omd.iteritems(multi=True))) == 5

    e_omd = OMD()
    e_omd.addlist('a', (x for x in []))
    assert len(e_omd) == 0
    assert e_omd.keys() == []
    assert e_omd.get('a') is None


def test_pop_all():
    omd = OMD()
    omd.add('even', 0)
    omd.add('odd', 1)
    omd.add('even', 2)

    assert omd.popall('odd') == [1]
    assert len(omd) == 1
    try:
        omd.popall('odd')
        assert False
    except KeyError:
        pass
    assert omd.popall('odd', None) is None

    assert omd.popall('even') == [0, 2]
    assert len(omd) == 0
    assert omd.popall('nope', None) is None

    assert OMD().popall('', None) is None


def test_reversed():
    from collections import OrderedDict

    for items in _ITEMSETS:
        omd = OMD(items)
        od = OrderedDict(items)
        for ik, ok in zip(reversed(od), reversed(omd)):
            assert ik == ok

    r100 = range(100)
    omd = OMD(zip(r100, r100))
    for i in r100:
        omd.add(i, i)
    r100 = list(reversed(r100))
    assert list(reversed(omd)) == r100

    omd = OMD()
    assert list(reversed(omd)) == list(reversed(omd.keys()))
    for i in range(20):
        for j in range(i):
            omd.add(i, i)
    assert list(reversed(omd)) == list(reversed(omd.keys()))


def test_setdefault():
    omd = OMD()
    empty_list = []
    x = omd.setdefault('1', empty_list)
    assert x is empty_list
    y = omd.setdefault('2')
    assert y is None
    assert omd.setdefault('1', None) is empty_list

    e_omd = OMD()
    e_omd.addlist(1, [])
    assert e_omd.popall(1, None) is None
    assert len(e_omd) == 0


def test_ior():
    omd_a = OMD(_ITEMSETS[1])
    omd_b = OMD(_ITEMSETS[2])
    omd_c = OMD(_ITEMSETS[1])

    omd_a_id = id(omd_a)
    omd_a |= omd_b
    omd_c.update(omd_b)

    assert omd_a_id == id(omd_a)
    assert omd_a == omd_c


def test_eq_none_items():
    # (None, None) items used to collide with the zip_longest fill value
    assert OMD([(None, None)]) != OMD([(None, None), (None, None)])
    assert OMD([(None, None), (None, None)]) != OMD([(None, None)])
    assert QueryParamDict([(None, None)]) != QueryParamDict([(None, None), (None, None)])


@pytest.mark.parametrize('omd_type', [OMD, QueryParamDict])
def test_update_iterable_repeated_new_key(omd_type):
    omd = omd_type()
    omd.update([('a', 1), ('a', 3)])
    assert omd.getlist('a') == [1, 3]

    omd = omd_type([('a', 0), ('b', 0)])
    omd.update([('a', 1), ('c', 2), ('a', 3), ('c', 4)])
    assert omd.getlist('a') == [1, 3]
    assert omd.getlist('c') == [2, 4]
    assert omd.getlist('b') == [0]


## END OMD TESTS

import string

def test_subdict():
    cap_map = {x: x.upper() for x in string.hexdigits}
    assert len(cap_map) == 22
    assert len(subdict(cap_map, drop=['a'])) == 21
    assert 'a' not in subdict(cap_map, drop=['a'])

    assert len(subdict(cap_map, keep=['a', 'b'])) == 2


def test_subdict_keep_type():
    omd = OMD({'a': 'A'})
    assert subdict(omd) == omd
    assert type(subdict(omd)) is OMD


def test_one_to_one():
    e = OneToOne({1:2})
    def ck(val, inv):
        assert (e, e.inv) == (val, inv)
    ck({1:2}, {2:1})
    e[2] = 3
    ck({1:2, 2:3}, {3:2, 2:1})
    e.clear()
    ck({}, {})
    e[1] = 1
    ck({1:1}, {1:1})
    e[1] = 2
    ck({1:2}, {2:1})
    e[3] = 2
    ck({3:2}, {2:3})
    del e[3]
    ck({}, {})
    e[1] = 2
    e.inv[2] = 3
    ck({3:2}, {2:3})
    del e.inv[2]
    ck({}, {})
    assert OneToOne({1:2, 3:4}).copy().inv == {2:1, 4:3}
    e[1] = 2
    e.pop(1)
    ck({}, {})
    e[1] = 2
    e.inv.pop(2)
    ck({}, {})
    e[1] = 2
    e.popitem()
    ck({}, {})
    e.setdefault(1)
    ck({1: None}, {None: 1})
    e.inv.setdefault(2)
    ck({1: None, None: 2}, {None: 1, 2: None})
    e.clear()
    e.update({})
    ck({}, {})
    e.update({1: 2}, cat="dog")
    ck({1:2, "cat":"dog"}, {2: 1, "dog":"cat"})

    # try various overlapping values
    oto = OneToOne({'a': 0, 'b': 0})
    assert len(oto) == len(oto.inv) == 1

    oto['c'] = 0
    assert len(oto) == len(oto.inv) == 1
    assert oto.inv[0] == 'c'

    oto.update({'z': 0, 'y': 0})
    assert len(oto) == len(oto.inv) == 1

    # test out unique classmethod
    with pytest.raises(ValueError):
        OneToOne.unique({'a': 0, 'b': 0})

    return


def test_one_to_one_update_iterator():
    oto = OneToOne()
    oto.update(iter([('a', 1), ('b', 2)]))
    assert oto == {'a': 1, 'b': 2}
    assert oto.inv == {1: 'a', 2: 'b'}

    # an unhashable value anywhere in the input leaves the mapping unchanged
    with pytest.raises(TypeError):
        oto.update([('c', 3), ('d', [])])
    assert oto == {'a': 1, 'b': 2}


def test_one_to_one_ior():
    oto = OneToOne({'a': 1})
    oto_id = id(oto)
    oto |= {'c': 2, 'd': 1}
    assert id(oto) == oto_id
    assert oto == {'c': 2, 'd': 1}
    assert oto.inv == {1: 'd', 2: 'c'}


def test_many_to_many():
    m2m = ManyToMany()
    assert len(m2m) == 0
    assert not m2m
    m2m.add(1, 'a')
    assert m2m
    m2m.add(1, 'b')
    assert len(m2m) == 1
    assert m2m[1] == frozenset(['a', 'b'])
    assert m2m.inv['a'] == frozenset([1])
    del m2m.inv['a']
    assert m2m[1] == frozenset(['b'])
    assert 1 in m2m
    del m2m.inv['b']
    assert 1 not in m2m
    m2m[1] = ('a', 'b')
    assert set(m2m.iteritems()) == {(1, 'a'), (1, 'b')}
    m2m.remove(1, 'a')
    m2m.remove(1, 'b')
    assert 1 not in m2m
    m2m.update([(1, 'a'), (2, 'b')])
    assert m2m.get(2) == frozenset(('b',))
    assert m2m.get(3) == frozenset(())
    assert ManyToMany(['ab', 'cd']) == ManyToMany(['ba', 'dc']).inv
    assert ManyToMany(ManyToMany(['ab', 'cd'])) == ManyToMany(['ab', 'cd'])

    m2m = ManyToMany({'a': 'b'})
    m2m.replace('a', 'B')
    # also test the repr while we're at it
    assert repr(m2m) == repr(ManyToMany([("B", "b")]))
    assert repr(m2m).startswith('ManyToMany(') and 'B' in repr(m2m)


def test_many_to_many_add_unhashable():
    m2m = ManyToMany()
    with pytest.raises(TypeError):
        m2m.add('new', [])
    assert len(m2m) == 0
    assert 'new' not in m2m


def test_many_to_many_copy_independent():
    orig = ManyToMany([('a', 1)])
    copied = ManyToMany(orig)
    copied.add('a', 2)
    assert orig['a'] == frozenset([1])
    assert orig.inv[1] == frozenset(['a'])
    orig.inv.add(1, 'z')
    assert copied.inv[1] == frozenset(['a'])


def test_many_to_many_replace_existing_key():
    m2m = ManyToMany([('a', 1), ('new', 2)])
    m2m.replace('a', 'new')
    assert 'a' not in m2m
    assert m2m['new'] == frozenset([1, 2])
    assert m2m.inv[1] == frozenset(['new'])
    assert m2m.inv[2] == frozenset(['new'])


def test_frozendict():
    efd = FrozenDict()
    assert isinstance(efd, dict)
    assert len(efd) == 0
    assert not efd
    assert repr(efd) == "FrozenDict({})"

    data = {'a': 'A', 'b': 'B'}
    fd = FrozenDict(data)

    assert bool(fd)
    assert len(fd) == 2
    assert fd['a'] == 'A'
    assert fd['b'] == 'B'
    assert sorted(fd.keys()) == ['a', 'b']
    assert sorted(fd.values()) == ['A', 'B']
    assert sorted(fd.items()) == [('a', 'A'), ('b', 'B')]
    assert 'a' in fd
    assert 'c' not in fd

    assert hash(fd)
    fd_map = {'fd': fd}
    assert fd_map['fd'] is fd

    with pytest.raises(TypeError):
        fd['c'] = 'C'
    with pytest.raises(TypeError):
        del fd['a']
    with pytest.raises(TypeError):
        fd.update(x='X')
    with pytest.raises(TypeError):
        fd.setdefault('x', [])
    with pytest.raises(TypeError):
        fd.pop('c')
    with pytest.raises(TypeError):
        fd.popitem()
    with pytest.raises(TypeError):
        fd.clear()


    import pickle
    fkfd = FrozenDict.fromkeys([2, 4, 6], value=0)
    assert pickle.loads(pickle.dumps(fkfd)) == fkfd

    assert sorted(fkfd.updated({8: 0}).keys()) == [2, 4, 6, 8]

    # try something with an unhashable value
    unfd = FrozenDict({'a': ['A']})
    with pytest.raises(TypeError) as excinfo:
        {unfd: 'val'}
    assert excinfo.type is FrozenHashError
    with pytest.raises(TypeError) as excinfo2:
        {unfd: 'val'}
    assert excinfo.value is excinfo2.value  # test cached exception

    return


@pytest.mark.skipif(sys.version_info < (3, 9), reason="requires python3.9 or higher")
def test_frozendict_ior():
    data = {'a': 'A', 'b': 'B'}
    fd = FrozenDict(data)

    with pytest.raises(TypeError, match=".*FrozenDict.*immutable.*"):
        fd |= fd


def test_frozendict_api():
    # all the read-only methods that are fine
    through_methods = ['__class__',
                       '__cmp__',
                       '__contains__',
                       '__delattr__',
                       '__dir__',
                       '__eq__',
                       '__format__',
                       '__ge__',
                       '__getattribute__',
                       '__getstate__',
                       '__getitem__',
                       '__getstate__',
                       '__gt__',
                       '__init__',
                       '__iter__',
                       '__le__',
                       '__len__',
                       '__lt__',
                       '__ne__',
                       '__new__',
                       '__or__',
                       '__reduce__',
                       '__reversed__',
                       '__ror__',
                       '__setattr__',
                       '__sizeof__',
                       '__str__',
                       'copy',
                       'get',
                       'has_key',
                       'items',
                       'iteritems',
                       'iterkeys',
                       'itervalues',
                       'keys',
                       'values',
                       'viewitems',
                       'viewkeys',
                       'viewvalues']

    fd = FrozenDict()
    ret = []
    for attrname in dir(fd):
        if attrname == '_hash':  # in the dir, even before it's set
            continue
        attr = getattr(fd, attrname)
        if not callable(attr):
            continue

        if getattr(FrozenDict, attrname) == getattr(dict, attrname, None) and attrname not in through_methods:
            assert attrname == False
            ret.append(attrname)

    import copy
    assert copy.copy(fd) is fd
