"""Add optimization and parametric study tables

Revision ID: 001
Revises:
Create Date: 2026-03-25

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create optimization_cases table
    op.create_table(
        'optimization_cases',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('case_id', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='draft'),
        sa.Column('created_by', sa.String(length=255), nullable=True),
        sa.Column('parameters', sa.JSON(), nullable=True),
        sa.Column('objectives', sa.JSON(), nullable=True),
        sa.Column('constraints', sa.JSON(), nullable=True),
        sa.Column('optimization_method', sa.String(length=50), nullable=False, server_default='genetic'),
        sa.Column('optimization_config', sa.JSON(), nullable=True),
        sa.Column('study_id', sa.String(length=64), nullable=True),
        sa.Column('optimization_result', sa.JSON(), nullable=True),
        sa.Column('tags', sa.JSON(), nullable=True),
        sa.Column('parent_case_id', sa.String(length=64), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_favorite', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('case_id')
    )
    op.create_index(op.f('ix_optimization_cases_case_id'), 'optimization_cases', ['case_id'], unique=True)
    op.create_index(op.f('ix_optimization_cases_study_id'), 'optimization_cases', ['study_id'], unique=False)
    op.create_index(op.f('ix_optimization_cases_parent_case_id'), 'optimization_cases', ['parent_case_id'], unique=False)

    # Create parametric_studies table
    op.create_table(
        'parametric_studies',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('study_id', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='pending'),
        sa.Column('created_by', sa.String(length=255), nullable=True),
        sa.Column('parameters', sa.JSON(), nullable=True),
        sa.Column('objectives', sa.JSON(), nullable=True),
        sa.Column('sampling_method', sa.String(length=50), nullable=False, server_default='latin_hypercube'),
        sa.Column('num_samples', sa.Integer(), nullable=False, server_default='10'),
        sa.Column('parallel', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('num_cores', sa.Integer(), nullable=True),
        sa.Column('samples_completed', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('samples_total', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('sensitivity_results', sa.JSON(), nullable=True),
        sa.Column('pareto_front', sa.JSON(), nullable=True),
        sa.Column('case_id', sa.String(length=64), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('started_at', sa.DateTime(), nullable=True),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('study_id')
    )
    op.create_index(op.f('ix_parametric_studies_study_id'), 'parametric_studies', ['study_id'], unique=True)
    op.create_index(op.f('ix_parametric_studies_case_id'), 'parametric_studies', ['case_id'], unique=False)

    # Create study_samples table
    op.create_table(
        'study_samples',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('sample_id', sa.String(length=64), nullable=False),
        sa.Column('study_id', sa.String(length=64), nullable=False),
        sa.Column('sample_index', sa.Integer(), nullable=False),
        sa.Column('parameter_values', sa.JSON(), nullable=True),
        sa.Column('objective_values', sa.JSON(), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='pending'),
        sa.Column('job_id', sa.String(length=64), nullable=True),
        sa.Column('execution_time', sa.Float(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('started_at', sa.DateTime(), nullable=True),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('sample_id'),
        sa.ForeignKeyConstraint(['study_id'], ['parametric_studies.study_id'], )
    )
    op.create_index(op.f('ix_study_samples_sample_id'), 'study_samples', ['sample_id'], unique=True)
    op.create_index(op.f('ix_study_samples_study_id'), 'study_samples', ['study_id'], unique=False)
    op.create_index(op.f('ix_study_samples_job_id'), 'study_samples', ['job_id'], unique=False)

    # Create benchmark_results table
    op.create_table(
        'benchmark_results',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('case_id', sa.String(length=64), nullable=False),
        sa.Column('case_name', sa.String(length=255), nullable=False),
        sa.Column('parameters', sa.JSON(), nullable=True),
        sa.Column('outputs', sa.JSON(), nullable=True),
        sa.Column('execution_time', sa.Float(), nullable=True),
        sa.Column('mesh_info', sa.JSON(), nullable=True),
        sa.Column('solver_info', sa.JSON(), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='completed'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('case_id')
    )
    op.create_index(op.f('ix_benchmark_results_case_id'), 'benchmark_results', ['case_id'], unique=True)

    # Create mpi_jobs table
    op.create_table(
        'mpi_jobs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('job_id', sa.String(length=64), nullable=False),
        sa.Column('job_name', sa.String(length=255), nullable=True),
        sa.Column('solver', sa.String(length=100), nullable=True),
        sa.Column('case_path', sa.String(length=1024), nullable=True),
        sa.Column('num_cores', sa.Integer(), nullable=False),
        sa.Column('nodes', sa.JSON(), nullable=True),
        sa.Column('scheduler', sa.String(length=50), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='pending'),
        sa.Column('submit_time', sa.DateTime(), nullable=True),
        sa.Column('start_time', sa.DateTime(), nullable=True),
        sa.Column('end_time', sa.DateTime(), nullable=True),
        sa.Column('exit_code', sa.Integer(), nullable=True),
        sa.Column('output_path', sa.String(length=1024), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('job_id')
    )
    op.create_index(op.f('ix_mpi_jobs_job_id'), 'mpi_jobs', ['job_id'], unique=True)


def downgrade() -> None:
    op.drop_index(op.f('ix_mpi_jobs_job_id'), table_name='mpi_jobs')
    op.drop_table('mpi_jobs')

    op.drop_index(op.f('ix_benchmark_results_case_id'), table_name='benchmark_results')
    op.drop_table('benchmark_results')

    op.drop_index(op.f('ix_study_samples_job_id'), table_name='study_samples')
    op.drop_index(op.f('ix_study_samples_study_id'), table_name='study_samples')
    op.drop_index(op.f('ix_study_samples_sample_id'), table_name='study_samples')
    op.drop_table('study_samples')

    op.drop_index(op.f('ix_parametric_studies_case_id'), table_name='parametric_studies')
    op.drop_index(op.f('ix_parametric_studies_study_id'), table_name='parametric_studies')
    op.drop_table('parametric_studies')

    op.drop_index(op.f('ix_optimization_cases_parent_case_id'), table_name='optimization_cases')
    op.drop_index(op.f('ix_optimization_cases_study_id'), table_name='optimization_cases')
    op.drop_index(op.f('ix_optimization_cases_case_id'), table_name='optimization_cases')
    op.drop_table('optimization_cases')
