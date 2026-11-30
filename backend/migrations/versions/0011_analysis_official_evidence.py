"""analyses.official_evidence: official notices found by the RAG agent.

ES: Guarda los avisos oficiales (fuente y URL) que el agente RAG usó como
    evidencia, para devolverlos en GET /analyses/{id}/verdict. No guarda texto
    del mensaje ni texto libre del modelo. Las filas existentes quedan con [].
EN: Stores the official notices (source and URL) the RAG agent used as
    evidence, to return them from GET /analyses/{id}/verdict. No message text
    and no free model text. Existing rows get [].

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-30 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0011"
down_revision: str | Sequence[str] | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "analyses",
        sa.Column(
            "official_evidence",
            postgresql.JSONB(),
            server_default=sa.text("'[]'"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("analyses", "official_evidence")
