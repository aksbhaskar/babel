"""
babel.messages.compile
~~~~~~~~~~~~~~~~~~~~~~

Compilation of ``gettext`` PO message catalogs to binary MO files.

:copyright: (c) 2013-2026 by the Babel Team.
:license: BSD, see LICENSE for more details.
"""

from __future__ import annotations

import logging
import os
import pathlib
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING

from babel.messages.catalog import Catalog, Message, TranslationError
from babel.messages.mofile import write_mo
from babel.messages.pofile import read_po

if TYPE_CHECKING:
    from babel.core import Locale


@dataclass(frozen=True)
class CatalogStatistics:
    """Translation statistics for a message catalog."""

    translated: int
    total: int

    @property
    def percentage(self) -> int:
        """Percentage of translated messages as an integer between 0 and 100."""
        if not self.total:
            return 0
        return self.translated * 100 // self.total


@dataclass(frozen=True)
class CompiledCatalog:
    """Result of compiling a single PO message catalog."""

    domain: str | None
    locale: str | Locale | None
    po_file: pathlib.Path
    mo_file: pathlib.Path
    catalog: Catalog
    errors: list[tuple[Message, list[TranslationError]]]
    statistics: CatalogStatistics
    skipped: bool = False


@dataclass(frozen=True)
class CompileResult:
    """Aggregate result of compiling one or more message catalogs."""

    catalogs: list[CompiledCatalog]

    @property
    def num_errors(self) -> int:
        """Total number of messages with translation errors across all catalogs."""
        return sum(len(item.errors) for item in self.catalogs)


def _get_po_mo_triples(
    *,
    directory: str | os.PathLike[str] | None,
    input_file: str | os.PathLike[str] | None,
    output_file: str | os.PathLike[str] | None,
    locale: str | Locale | None,
    domain: str | None,
) -> Iterator[tuple[str | Locale | None, pathlib.Path, pathlib.Path]]:
    if not input_file:
        assert directory is not None
        assert domain is not None
        dir_path = pathlib.Path(directory)
        if locale:
            lc_messages_path = dir_path / str(locale) / "LC_MESSAGES"
            po_file = lc_messages_path / f"{domain}.po"
            yield locale, po_file, po_file.with_suffix(".mo")
        else:
            for locale_path in dir_path.iterdir():
                po_file = locale_path / "LC_MESSAGES" / f"{domain}.po"
                if po_file.exists():
                    yield locale_path.name, po_file, po_file.with_suffix(".mo")
    else:
        po_file = pathlib.Path(input_file)
        if output_file:
            mo_file = pathlib.Path(output_file)
        else:
            assert directory is not None
            assert locale is not None
            assert domain is not None
            mo_file = pathlib.Path(directory) / str(locale) / "LC_MESSAGES" / f"{domain}.mo"
        yield locale, po_file, mo_file


def compile_catalog(
    *,
    directory: str | os.PathLike[str] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    output_file: str | os.PathLike[str] | None = None,
    locale: str | Locale | None = None,
    domains: Iterable[str] | None = None,
    use_fuzzy: bool = False,
    logger: logging.Logger | None = None,
) -> CompileResult:
    """Compile PO message catalogs into binary MO files.

    Either pass ``directory`` together with ``domains`` (and optionally a single
    ``locale``), or pass an explicit ``input_file`` with ``output_file`` (or with
    ``directory``, ``locale``, and ``domains`` to derive the output path).

    Catalogs marked as fuzzy are skipped unless ``use_fuzzy`` is set. Each
    catalog's translation statistics and validation errors are returned in the
    :class:`CompileResult`.

    :param directory: base directory containing ``<locale>/LC_MESSAGES/<domain>.po``
    :param input_file: path to an explicit PO input file
    :param output_file: path to an explicit MO output file
    :param locale: locale of the catalog to compile, or ``None`` to compile all
                   locales found under ``directory``
    :param domains: iterable of catalog domain names (required whenever
                    ``directory`` is used to locate input or output files)
    :param use_fuzzy: also include fuzzy translations and compile fuzzy catalogs
    :param logger: optional logger for progress and validation error messages
    :return: a :class:`CompileResult` containing per-catalog details and statistics
    :raises ValueError: if the provided path/domain arguments are incomplete
    :raises TypeError: if ``domains`` is passed as a single string instead of an iterable
    :raises FileNotFoundError: if no message catalogs are found for a domain, or if
                               an input PO file does not exist
    """
    if not input_file and not directory:
        raise ValueError('you must specify either the input file or the base directory')
    if not output_file and not directory:
        raise ValueError('you must specify either the output file or the base directory')
    if input_file and not output_file and not locale:
        raise ValueError('locale must be specified when output_file is not provided')

    if isinstance(domains, (str, bytes)):
        raise TypeError('domains must be an iterable of domain names, not a string')

    domain_list: list[str | None]
    if domains is None:
        if input_file and output_file:
            domain_list = [None]
        else:
            raise ValueError('domains must be specified when compiling from a directory')
    else:
        domain_list = list(domains)
        if not domain_list:
            raise ValueError('domains must not be empty')

    compiled_catalogs: list[CompiledCatalog] = []

    for domain in domain_list:
        triples = list(
            _get_po_mo_triples(
                directory=directory,
                input_file=input_file,
                output_file=output_file,
                locale=locale,
                domain=domain,
            ),
        )
        if not triples:
            raise FileNotFoundError(f'no message catalogs found for domain {domain!r}')

        for catalog_locale, po_file, mo_file in triples:
            with open(po_file, 'rb') as infile:
                catalog = read_po(infile, catalog_locale)

            translated = sum(1 for message in list(catalog)[1:] if message.string)
            statistics = CatalogStatistics(translated=translated, total=len(catalog))

            if catalog.fuzzy and not use_fuzzy:
                if logger is not None:
                    logger.info('catalog %s is marked as fuzzy, skipping', po_file)
                compiled_catalogs.append(
                    CompiledCatalog(
                        domain=domain,
                        locale=catalog_locale,
                        po_file=po_file,
                        mo_file=mo_file,
                        catalog=catalog,
                        errors=[],
                        statistics=statistics,
                        skipped=True,
                    ),
                )
                continue

            catalog_errors = list(catalog.check())
            if logger is not None:
                for message, errors in catalog_errors:
                    for error in errors:
                        logger.error('error: %s:%d: %s', po_file, message.lineno, error)
                logger.info('compiling catalog %s to %s', po_file, mo_file)

            with open(mo_file, 'wb') as outfile:
                write_mo(outfile, catalog, use_fuzzy=use_fuzzy)

            compiled_catalogs.append(
                CompiledCatalog(
                    domain=domain,
                    locale=catalog_locale,
                    po_file=po_file,
                    mo_file=mo_file,
                    catalog=catalog,
                    errors=catalog_errors,
                    statistics=statistics,
                    skipped=False,
                ),
            )

    return CompileResult(catalogs=compiled_catalogs)
