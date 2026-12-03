"""Knowledge base chunks stored in Postgres with pgvector."""

import psycopg
from pgvector import Vector
from psycopg import sql

from scoutbot.interfaces import KnowledgeRepository, KnowledgeRepositoryError
from scoutbot.schema import KnowledgeChunk

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS {table} (
    id          bigserial PRIMARY KEY,
    source      text NOT NULL,
    chunk_index int  NOT NULL,
    content     text NOT NULL,
    embedding   vector({dimensions}) NOT NULL,
    UNIQUE (source, chunk_index)
)
"""
DELETE_SOURCE = "DELETE FROM {table} WHERE source = %s"
INSERT_CHUNK = """
INSERT INTO {table} (source, chunk_index, content, embedding)
VALUES (%s, %s, %s, %s)
"""

# One SQL statement plus the values for its %s placeholders.
Statement = tuple[sql.Composed, tuple | None]


class PgVectorKnowledgeRepository(KnowledgeRepository):
    """Stores chunks in one pgvector table; creates the table if it is missing.

    Every psycopg error is turned into a KnowledgeRepositoryError, so callers
    never need to know that Postgres is behind this class.
    """

    def __init__(
        self, conn: psycopg.Connection, dimensions: int, table: str = "kb_chunks"
    ) -> None:
        """Remember the connection and make sure the table exists."""
        self.conn = conn
        self.table = sql.Identifier(table)
        create = sql.SQL(CREATE_TABLE).format(
            table=self.table, dimensions=sql.Literal(dimensions)
        )
        self.run_in_transaction([(create, None)], f"Could not create table {table}")

    def replace_source(self, source: str, chunks: list[KnowledgeChunk]) -> None:
        """Delete the file's old chunks and insert the new ones, all or nothing."""
        delete = sql.SQL(DELETE_SOURCE).format(table=self.table)
        insert = sql.SQL(INSERT_CHUNK).format(table=self.table)
        statements: list[Statement] = [(delete, (source,))]
        for chunk in chunks:
            values = (chunk.source, chunk.index, chunk.content, Vector(chunk.embedding))
            statements.append((insert, values))
        self.run_in_transaction(statements, f"Could not store chunks of {source}")

    def run_in_transaction(self, statements: list[Statement], error: str) -> None:
        """Run the statements and commit; on any database error roll back and raise."""
        try:
            with self.conn.cursor() as cursor:
                for statement, values in statements:
                    cursor.execute(statement, values)
            self.conn.commit()
        except psycopg.Error as e:
            self.conn.rollback()
            raise KnowledgeRepositoryError(f"{error}: {e}") from e
