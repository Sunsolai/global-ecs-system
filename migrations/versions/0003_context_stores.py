"""context stores

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-02 02:00:00.000000+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _audit_columns() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "dp_sources",
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=256), nullable=False),
        sa.Column("source_type", sa.String(length=64), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        *_audit_columns(),
        sa.PrimaryKeyConstraint("tenant_id", "id", name=op.f("pk_dp_sources")),
    )
    op.create_index("ix_dp_sources_tenant", "dp_sources", ["tenant_id"])

    op.create_table(
        "dp_records",
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("layer", sa.String(length=16), nullable=False),
        sa.Column("record_type", sa.String(length=64), nullable=False, server_default="generic"),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("quality", sa.JSON(), nullable=True),
        sa.Column("parent_id", sa.String(length=64), nullable=True),
        *_audit_columns(),
        sa.PrimaryKeyConstraint("tenant_id", "id", name=op.f("pk_dp_records")),
    )
    op.create_index("ix_dp_records_tenant_layer", "dp_records", ["tenant_id", "layer"])

    op.create_table(
        "kn_assets",
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("modality", sa.String(length=32), nullable=False),
        sa.Column("content_uri", sa.String(length=1024), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("vector_id", sa.String(length=128), nullable=True),
        *_audit_columns(),
        sa.PrimaryKeyConstraint("tenant_id", "id", name=op.f("pk_kn_assets")),
    )
    op.create_index("ix_kn_assets_tenant_status", "kn_assets", ["tenant_id", "review_status"])

    op.create_table(
        "cr_copies",
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("product_name", sa.String(length=512), nullable=False),
        sa.Column("template", sa.String(length=64), nullable=False),
        sa.Column("brand_tone", sa.String(length=64), nullable=False, server_default="professional"),
        sa.Column("keywords", sa.JSON(), nullable=False),
        sa.Column("variants", sa.JSON(), nullable=False),
        sa.Column("compliance", sa.JSON(), nullable=True),
        *_audit_columns(),
        sa.PrimaryKeyConstraint("tenant_id", "id", name=op.f("pk_cr_copies")),
    )
    op.create_index("ix_cr_copies_tenant", "cr_copies", ["tenant_id"])

    op.create_table(
        "as_sessions",
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("trainee_id", sa.String(length=128), nullable=False),
        sa.Column("scenario", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("dialogue", sa.JSON(), nullable=False),
        sa.Column("report", sa.JSON(), nullable=True),
        *_audit_columns(),
        sa.PrimaryKeyConstraint("tenant_id", "id", name=op.f("pk_as_sessions")),
    )
    op.create_index("ix_as_sessions_tenant_status", "as_sessions", ["tenant_id", "status"])

    op.create_table(
        "vc_projects",
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("source_uri", sa.String(length=1024), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("transcript", sa.JSON(), nullable=False),
        sa.Column("highlights", sa.JSON(), nullable=False),
        sa.Column("clips", sa.JSON(), nullable=False),
        *_audit_columns(),
        sa.PrimaryKeyConstraint("tenant_id", "id", name=op.f("pk_vc_projects")),
    )
    op.create_index("ix_vc_projects_tenant_status", "vc_projects", ["tenant_id", "status"])

    op.create_table(
        "ft_datasets",
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=256), nullable=False),
        sa.Column("format", sa.String(length=16), nullable=False),
        sa.Column("record_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("source_query", sa.Text(), nullable=False, server_default=""),
        sa.Column("file_path", sa.String(length=1024), nullable=False, server_default=""),
        *_audit_columns(),
        sa.PrimaryKeyConstraint("tenant_id", "id", name=op.f("pk_ft_datasets")),
    )
    op.create_index("ix_ft_datasets_tenant", "ft_datasets", ["tenant_id"])

    op.create_table(
        "ft_jobs",
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("dataset_id", sa.String(length=64), nullable=False),
        sa.Column("base_model", sa.String(length=128), nullable=False),
        sa.Column("lora_rank", sa.Integer(), nullable=False, server_default="8"),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("metrics", sa.JSON(), nullable=False),
        sa.Column("ab_compare", sa.JSON(), nullable=True),
        sa.Column("completed_at", sa.String(length=64), nullable=True),
        *_audit_columns(),
        sa.PrimaryKeyConstraint("tenant_id", "id", name=op.f("pk_ft_jobs")),
    )
    op.create_index("ix_ft_jobs_tenant_status", "ft_jobs", ["tenant_id", "status"])

    op.create_table(
        "sdd_runs",
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("spec_text", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("current_stage", sa.String(length=32), nullable=True),
        sa.Column("stage_results", sa.JSON(), nullable=False),
        sa.Column("completed_at", sa.String(length=64), nullable=True),
        *_audit_columns(),
        sa.PrimaryKeyConstraint("tenant_id", "id", name=op.f("pk_sdd_runs")),
    )
    op.create_index("ix_sdd_runs_tenant_status", "sdd_runs", ["tenant_id", "status"])

    op.create_table(
        "platform_jobs",
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("topic", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column("error", sa.Text(), nullable=False, server_default=""),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("resource_id", sa.String(length=64), nullable=False, server_default=""),
        *_audit_columns(),
        sa.PrimaryKeyConstraint("tenant_id", "id", name=op.f("pk_platform_jobs")),
    )
    op.create_index("ix_platform_jobs_tenant_status", "platform_jobs", ["tenant_id", "status"])
    op.create_index("ix_platform_jobs_status", "platform_jobs", ["status"])

    op.create_table(
        "worker_offsets",
        sa.Column("topic", sa.String(length=64), nullable=False),
        sa.Column("last_id", sa.String(length=128), nullable=False, server_default=""),
        *_audit_columns(),
        sa.PrimaryKeyConstraint("topic", name=op.f("pk_worker_offsets")),
    )


def downgrade() -> None:
    op.drop_table("worker_offsets")
    op.drop_index("ix_platform_jobs_status", table_name="platform_jobs")
    op.drop_index("ix_platform_jobs_tenant_status", table_name="platform_jobs")
    op.drop_table("platform_jobs")
    op.drop_index("ix_sdd_runs_tenant_status", table_name="sdd_runs")
    op.drop_table("sdd_runs")
    op.drop_index("ix_ft_jobs_tenant_status", table_name="ft_jobs")
    op.drop_table("ft_jobs")
    op.drop_index("ix_ft_datasets_tenant", table_name="ft_datasets")
    op.drop_table("ft_datasets")
    op.drop_index("ix_vc_projects_tenant_status", table_name="vc_projects")
    op.drop_table("vc_projects")
    op.drop_index("ix_as_sessions_tenant_status", table_name="as_sessions")
    op.drop_table("as_sessions")
    op.drop_index("ix_cr_copies_tenant", table_name="cr_copies")
    op.drop_table("cr_copies")
    op.drop_index("ix_kn_assets_tenant_status", table_name="kn_assets")
    op.drop_table("kn_assets")
    op.drop_index("ix_dp_records_tenant_layer", table_name="dp_records")
    op.drop_table("dp_records")
    op.drop_index("ix_dp_sources_tenant", table_name="dp_sources")
    op.drop_table("dp_sources")
