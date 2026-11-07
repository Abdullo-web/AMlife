"""
Индексы для быстрого поиска по подстроке в PostgreSQL (расширение pg_trgm).

Поиск в API (?search=, ?city=) — это icontains. Django превращает его в
    UPPER("поле"::text) LIKE UPPER('%слово%')
Обычный индекс такой запрос не ускоряет: база читает всю таблицу.
GIN-индекс с gin_trgm_ops по тому же выражению — ускоряет (для слов от 3 букв).

Используется в миграциях. На другой базе (не PostgreSQL) ничего не делает.
"""

import logging

logger = logging.getLogger(__name__)


def _index_name(table, column):
    return f'{table}_{column}_trgm'[:63]


def trigram_indexes(table, columns):
    """Возвращает пару функций (создать, удалить) для migrations.RunPython."""

    def create(apps, schema_editor):
        if schema_editor.connection.vendor != 'postgresql':
            return
        with schema_editor.connection.cursor() as cursor:
            try:
                # Расширение «доверенное»: включить его может владелец базы
                cursor.execute('SAVEPOINT trgm')
                cursor.execute('CREATE EXTENSION IF NOT EXISTS pg_trgm')
                cursor.execute('RELEASE SAVEPOINT trgm')
            except Exception as error:
                cursor.execute('ROLLBACK TO SAVEPOINT trgm')
                # Без индексов поиск работает, только медленнее — деплой не ломаем
                logger.warning('pg_trgm недоступно, индексы поиска не созданы: %s', error)
                return
            for column in columns:
                cursor.execute(
                    f'CREATE INDEX IF NOT EXISTS "{_index_name(table, column)}" '
                    f'ON "{table}" USING gin ((UPPER("{column}"::text)) gin_trgm_ops)'
                )

    def drop(apps, schema_editor):
        if schema_editor.connection.vendor != 'postgresql':
            return
        with schema_editor.connection.cursor() as cursor:
            for column in columns:
                cursor.execute(f'DROP INDEX IF EXISTS "{_index_name(table, column)}"')

    return create, drop
