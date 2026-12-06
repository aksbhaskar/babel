"""
babel.messages
~~~~~~~~~~~~~~

Support for ``gettext`` message catalogs.

:copyright: (c) 2013-2026 by the Babel Team.
:license: BSD, see LICENSE for more details.
"""

from babel.messages.catalog import (
    Catalog,
    Message,
    TranslationError,
)
from babel.messages.compile import (
    CatalogStatistics,
    CompiledCatalog,
    CompileResult,
    compile_catalog,
)

__all__ = [
    "Catalog",
    "CatalogStatistics",
    "CompileResult",
    "CompiledCatalog",
    "Message",
    "TranslationError",
    "compile_catalog",
]
