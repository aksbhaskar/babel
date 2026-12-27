import pytest

from babel import lists, units


@pytest.mark.parametrize(
    ('list', 'locale', 'expected'),
    [
        ([], 'en', ''),
        (['string'], 'en', 'string'),
        (['string1', 'string2'], 'en', 'string1 and string2'),
        (['string1', 'string2', 'string3'], 'en', 'string1, string2, and string3'),
        (['string1', 'string2', 'string3'], 'zh', 'string1、string2和string3'),
        (
            ['string1', 'string2', 'string3', 'string4'],
            'ne',
            'string1, string2, string3 र string4',
        ),
    ],
)
def test_format_list(list, locale, expected):
    assert lists.format_list(list, locale=locale) == expected


def test_format_list_error():
    with pytest.raises(ValueError):
        lists.format_list(['a', 'b', 'c'], style='orange', locale='en')


@pytest.mark.parametrize(
    ('pattern', 'expected'),
    [
        ('{0} / {1}', 'a+b / c / d / e / f / g / h / i / j&k'),
        ('{0}{1}', 'a+bcdefghij&k'),
        ('{1}:{0}', 'j:i:h:g:f:e:d:c:a+b&k'),
        ('{0}{{x}}{1}', 'a+b{x}c{x}d{x}e{x}f{x}g{x}h{x}i{x}j&k'),
    ],
)
def test_format_list_middle_patterns(monkeypatch, pattern, expected):
    patterns = {'start': '{0}+{1}', 'middle': pattern, 'end': '{0}&{1}'}
    monkeypatch.setattr(lists, '_resolve_list_style', lambda *_: patterns)
    assert lists.format_list(tuple('abcdefghijk'), locale='en') == expected


def test_format_list_middle_custom_format():
    class Upper(str):
        def __format__(self, spec):
            return self.upper()

    items = list('abcdefghijkl')
    items[2] = Upper('c')
    assert lists.format_list(items, locale='en') == 'a, b, C, d, e, f, g, h, i, j, k, and l'


def test_issue_1098():
    one_foot = units.format_unit(1, "length-foot", length="short", locale="zh_CN")
    five_inches = units.format_unit(5, "length-inch", length="short", locale="zh_CN")
    # zh-CN does not specify the "unit" style, so we fall back to "unit-short" style.
    assert (
        lists.format_list([one_foot, five_inches], style="unit", locale="zh_CN")
        == lists.format_list([one_foot, five_inches], style="unit-short", locale="zh_CN")
        ==
        # Translation verified using Google Translate. It would add more spacing, but the glyphs are correct.
        "1英尺5英寸"
    )


def test_lists_default_locale_deprecation():
    with pytest.warns(DeprecationWarning):
        _ = lists.DEFAULT_LOCALE
