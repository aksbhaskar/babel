#
# Copyright (C) 2007-2011 Edgewall Software, 2013-2026 the Babel team
# All rights reserved.
#
# This software is licensed as described in the file LICENSE, which
# you should have received as part of this distribution. The terms
# are also available at https://github.com/python-babel/babel/blob/master/LICENSE.
#
# This software consists of voluntary contributions made by many
# individuals. For the exact contribution history, see the revision
# history and logs, available at https://github.com/python-babel/babel/commits/master/.

from __future__ import annotations

import logging

import pytest

from babel import Locale
from babel.messages import (
    CatalogStatistics,
    CompiledCatalog,
    CompileResult,
    compile_catalog,
)
from babel.messages.mofile import read_mo


def _write_po(path, content, *, header=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    if header:
        content = 'msgid ""\nmsgstr "Content-Type: text/plain; charset=UTF-8\\n"\n\n' + content
    path.write_text(content, encoding='utf-8')


def test_compile_catalog_explicit_files(tmp_path):
    po_file = tmp_path / 'sample.po'
    mo_file = tmp_path / 'sample.mo'
    _write_po(
        po_file,
        'msgid "hello"\nmsgstr "hei"\n\nmsgid "world"\nmsgstr ""\n',
    )

    result = compile_catalog(input_file=po_file, output_file=mo_file, locale='fi_FI')

    assert isinstance(result, CompileResult)
    assert result.num_errors == 0
    assert len(result.catalogs) == 1

    item = result.catalogs[0]
    assert isinstance(item, CompiledCatalog)
    assert item.domain is None
    assert item.locale == 'fi_FI'
    assert item.po_file == po_file
    assert item.mo_file == mo_file
    assert item.skipped is False
    assert item.errors == []
    assert item.statistics == CatalogStatistics(translated=1, total=2)
    assert item.statistics.percentage == 50

    assert mo_file.is_file()
    with mo_file.open('rb') as fp:
        compiled = read_mo(fp)
    assert compiled['hello'].string == 'hei'


def test_compile_catalog_directory_all_locales(tmp_path):
    locales = ('fi_FI', 'sv_SE')
    for loc in locales:
        _write_po(
            tmp_path / loc / 'LC_MESSAGES' / 'messages.po',
            f'msgid "greeting"\nmsgstr "hi-{loc}"\n',
        )

    result = compile_catalog(directory=tmp_path, domains=('messages',))

    assert result.num_errors == 0
    assert {item.locale for item in result.catalogs} == set(locales)
    for item in result.catalogs:
        assert item.domain == 'messages'
        assert item.mo_file.is_file()
        assert item.statistics == CatalogStatistics(translated=1, total=1)
        assert item.statistics.percentage == 100


def test_compile_catalog_directory_single_locale_object_and_multidomain(tmp_path):
    locale = Locale.parse('de_DE')
    for domain in ('foo', 'bar'):
        _write_po(
            tmp_path / 'de_DE' / 'LC_MESSAGES' / f'{domain}.po',
            f'msgid "k"\nmsgstr "v-{domain}"\n',
        )

    result = compile_catalog(
        directory=tmp_path,
        locale=locale,
        domains=('foo', 'bar'),
    )

    assert result.num_errors == 0
    assert [item.domain for item in result.catalogs] == ['foo', 'bar']
    for item in result.catalogs:
        assert item.locale == locale
        assert item.mo_file.is_file()


def test_compile_catalog_input_file_with_directory(tmp_path):
    po_file = tmp_path / 'custom.po'
    _write_po(po_file, 'msgid "a"\nmsgstr "b"\n')
    out_dir = tmp_path / 'locale'
    (out_dir / 'fr_FR' / 'LC_MESSAGES').mkdir(parents=True)

    result = compile_catalog(
        input_file=po_file,
        directory=out_dir,
        locale='fr_FR',
        domains=('app',),
    )

    assert len(result.catalogs) == 1
    expected_mo = out_dir / 'fr_FR' / 'LC_MESSAGES' / 'app.mo'
    assert result.catalogs[0].mo_file == expected_mo
    assert expected_mo.is_file()


def test_compile_catalog_fuzzy_skipped_and_included(tmp_path):
    po_file = tmp_path / 'fuzzy.po'
    mo_file = tmp_path / 'fuzzy.mo'
    _write_po(
        po_file,
        '#, fuzzy\nmsgid ""\nmsgstr "Project-Id-Version: test\\n"\n\n'
        'msgid "hello"\nmsgstr "hei"\n',
        header=False,
    )

    skipped = compile_catalog(input_file=po_file, output_file=mo_file, locale='fi_FI')
    assert len(skipped.catalogs) == 1
    assert skipped.catalogs[0].skipped is True
    assert skipped.catalogs[0].statistics == CatalogStatistics(translated=1, total=1)
    assert not mo_file.exists()

    compiled = compile_catalog(
        input_file=po_file,
        output_file=mo_file,
        locale='fi_FI',
        use_fuzzy=True,
    )
    assert len(compiled.catalogs) == 1
    assert compiled.catalogs[0].skipped is False
    assert mo_file.is_file()


def test_compile_catalog_reports_check_errors_and_logs(tmp_path, caplog):
    po_file = tmp_path / 'bad.po'
    mo_file = tmp_path / 'bad.mo'
    _write_po(
        po_file,
        '#, python-format\nmsgid "Hello %(name)s"\nmsgstr "Hei %(wrong)s"\n',
    )

    logger = logging.getLogger('test.babel.compile')
    with caplog.at_level(logging.INFO, logger=logger.name):
        result = compile_catalog(
            input_file=po_file,
            output_file=mo_file,
            locale='fi_FI',
            logger=logger,
        )

    assert result.num_errors == 1
    assert len(result.catalogs[0].errors) == 1
    assert any('error:' in record.message for record in caplog.records)
    assert any('compiling catalog' in record.message for record in caplog.records)
    assert not any('translated in' in record.message for record in caplog.records)


def test_compile_catalog_empty_catalog_statistics(tmp_path):
    po_file = tmp_path / 'empty.po'
    mo_file = tmp_path / 'empty.mo'
    _write_po(po_file, '', header=False)

    result = compile_catalog(input_file=po_file, output_file=mo_file, use_fuzzy=True)
    assert result.catalogs[0].statistics == CatalogStatistics(translated=0, total=0)
    assert result.catalogs[0].statistics.percentage == 0


def test_compile_catalog_missing_catalogs_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError, match='no message catalogs found'):
        compile_catalog(directory=tmp_path, domains=('missing',))


def test_compile_catalog_validation_errors(tmp_path):
    with pytest.raises(ValueError, match='input file or the base directory'):
        compile_catalog(output_file=tmp_path / 'out.mo')

    with pytest.raises(ValueError, match='output file or the base directory'):
        compile_catalog(input_file=tmp_path / 'in.po')

    with pytest.raises(ValueError, match='locale must be specified'):
        compile_catalog(
            input_file=tmp_path / 'in.po',
            directory=tmp_path,
            domains=('messages',),
        )

    with pytest.raises(ValueError, match='domains must be specified'):
        compile_catalog(directory=tmp_path)

    with pytest.raises(ValueError, match='domains must not be empty'):
        compile_catalog(directory=tmp_path, domains=())

    with pytest.raises(TypeError, match='not a string'):
        compile_catalog(directory=tmp_path, domains='messages')
