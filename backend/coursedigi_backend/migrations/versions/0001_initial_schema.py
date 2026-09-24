"""initial schema

Generated with `alembic revision --autogenerate` against MySQL 8, then reviewed by hand:
- every table is InnoDB, utf8mb4 / utf8mb4_0900_ai_ci (Devanagari-safe);
- bilingual text is split into *_en / *_hi columns;
- server defaults use sa.func.now() so the same migration also runs on SQLite (tests);
- users / user_answers / course_progress / outcomes are PLACEHOLDERS for later (no v1 code writes them).

Revision ID: 0001
Revises: 
Create Date: 2026-09-24 07:20:16.521301
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    op.create_table('cities',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('name_en', sa.String(length=255), nullable=False),
    sa.Column('name_hi', sa.String(length=255), nullable=False),
    sa.Column('state_en', sa.String(length=255), nullable=False),
    sa.Column('state_hi', sa.String(length=255), nullable=False),
    sa.Column('aliases', sa.JSON(), nullable=False),
    sa.Column('tier', sa.Integer(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_index('ix_cities_state', 'cities', ['state_en'], unique=False)
    op.create_table('courses',
    sa.Column('id', sa.String(length=191), nullable=False),
    sa.Column('title_en', sa.String(length=512), nullable=False),
    sa.Column('title_hi', sa.String(length=512), nullable=False),
    sa.Column('provider', sa.String(length=255), nullable=False),
    sa.Column('url', sa.Text(), nullable=False),
    sa.Column('url_normalized', sa.Text(), nullable=False),
    sa.Column('url_hash', sa.String(length=64), nullable=False),
    sa.Column('cost_inr', sa.Integer(), nullable=True),
    sa.Column('cost_note_en', sa.Text(), nullable=True),
    sa.Column('cost_note_hi', sa.Text(), nullable=True),
    sa.Column('total_hours', sa.Float(), nullable=True),
    sa.Column('languages', sa.JSON(), nullable=True),
    sa.Column('device', sa.String(length=16), nullable=True),
    sa.Column('credential_en', sa.Text(), nullable=True),
    sa.Column('credential_hi', sa.Text(), nullable=True),
    sa.Column('recognition', sa.String(length=16), nullable=True),
    sa.Column('free_alternative_id', sa.String(length=191), nullable=True),
    sa.Column('why_paid_en', sa.Text(), nullable=True),
    sa.Column('why_paid_hi', sa.Text(), nullable=True),
    sa.Column('level', sa.Integer(), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('skills_confidence', sa.Float(), nullable=True),
    sa.Column('source', sa.String(length=64), nullable=False),
    sa.Column('source_url', sa.Text(), nullable=True),
    sa.Column('verified', sa.Boolean(), nullable=False),
    sa.Column('verified_at', sa.Date(), nullable=True),
    sa.Column('fetched_at', sa.DateTime(), nullable=True),
    sa.Column('raw_hash', sa.String(length=64), nullable=True),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('is_complete', sa.Boolean(), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_index('ix_courses_recommendable', 'courses', ['active', 'is_complete'], unique=False)
    op.create_index('ix_courses_source', 'courses', ['source'], unique=False)
    op.create_index('ix_courses_url_hash', 'courses', ['url_hash'], unique=False)
    op.create_table('data_loads',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('kind', sa.String(length=32), nullable=False),
    sa.Column('source_file', sa.String(length=1024), nullable=False),
    sa.Column('sha256', sa.String(length=64), nullable=False),
    sa.Column('rows_read', sa.Integer(), nullable=False),
    sa.Column('rows_loaded', sa.Integer(), nullable=False),
    sa.Column('rows_skipped', sa.Integer(), nullable=False),
    sa.Column('details', sa.JSON(), nullable=True),
    sa.Column('loaded_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_index('ix_data_loads_kind', 'data_loads', ['kind', 'loaded_at'], unique=False)
    op.create_table('fields',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('name_en', sa.String(length=255), nullable=False),
    sa.Column('name_hi', sa.String(length=255), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_table('skills',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('name_en', sa.String(length=255), nullable=False),
    sa.Column('name_hi', sa.String(length=255), nullable=False),
    sa.Column('label_en', sa.String(length=255), nullable=True),
    sa.Column('label_hi', sa.String(length=255), nullable=True),
    sa.Column('hint_en', sa.String(length=255), nullable=True),
    sa.Column('hint_hi', sa.String(length=255), nullable=True),
    sa.Column('category', sa.String(length=16), nullable=False),
    sa.Column('level', sa.Integer(), nullable=False),
    sa.Column('onboarding', sa.Boolean(), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.Column('keywords', sa.JSON(), nullable=True),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_index('ix_skills_onboarding', 'skills', ['onboarding', 'sort_order'], unique=False)
    op.create_table('course_fields',
    sa.Column('course_id', sa.String(length=191), nullable=False),
    sa.Column('field_id', sa.String(length=64), nullable=False),
    sa.ForeignKeyConstraint(['course_id'], ['courses.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['field_id'], ['fields.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('course_id', 'field_id'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_index('ix_course_fields_field', 'course_fields', ['field_id'], unique=False)
    op.create_table('course_prerequisites',
    sa.Column('course_id', sa.String(length=191), nullable=False),
    sa.Column('prerequisite_id', sa.String(length=191), nullable=False),
    sa.ForeignKeyConstraint(['course_id'], ['courses.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['prerequisite_id'], ['courses.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('course_id', 'prerequisite_id'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_index('ix_course_prereq_prereq', 'course_prerequisites', ['prerequisite_id'], unique=False)
    op.create_table('course_skills',
    sa.Column('course_id', sa.String(length=191), nullable=False),
    sa.Column('skill_id', sa.String(length=64), nullable=False),
    sa.ForeignKeyConstraint(['course_id'], ['courses.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['skill_id'], ['skills.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('course_id', 'skill_id'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_index('ix_course_skills_skill', 'course_skills', ['skill_id'], unique=False)
    op.create_table('roles',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('field_id', sa.String(length=64), nullable=False),
    sa.Column('title_en', sa.String(length=255), nullable=False),
    sa.Column('title_hi', sa.String(length=255), nullable=False),
    sa.Column('summary_en', sa.Text(), nullable=False),
    sa.Column('summary_hi', sa.Text(), nullable=False),
    sa.Column('min_qualification', sa.String(length=16), nullable=False),
    sa.Column('accepted_subjects', sa.JSON(), nullable=False),
    sa.Column('requires_teaching_qual', sa.JSON(), nullable=False),
    sa.Column('english_min', sa.String(length=8), nullable=False),
    sa.Column('device_min', sa.String(length=16), nullable=False),
    sa.Column('interests', sa.JSON(), nullable=False),
    sa.Column('salary_min_inr', sa.Integer(), nullable=True),
    sa.Column('salary_max_inr', sa.Integer(), nullable=True),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['field_id'], ['fields.id'], ),
    sa.PrimaryKeyConstraint('id'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_index('ix_roles_field', 'roles', ['field_id'], unique=False)
    op.create_table('skill_prerequisites',
    sa.Column('skill_id', sa.String(length=64), nullable=False),
    sa.Column('prerequisite_id', sa.String(length=64), nullable=False),
    sa.ForeignKeyConstraint(['prerequisite_id'], ['skills.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['skill_id'], ['skills.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('skill_id', 'prerequisite_id'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_index('ix_skill_prereq_prereq', 'skill_prerequisites', ['prerequisite_id'], unique=False)
    op.create_table('role_demand',
    sa.Column('city_id', sa.String(length=64), nullable=False),
    sa.Column('role_id', sa.String(length=64), nullable=False),
    sa.Column('postings_total', sa.Integer(), nullable=False),
    sa.Column('window_start', sa.Date(), nullable=False),
    sa.Column('window_end', sa.Date(), nullable=False),
    sa.ForeignKeyConstraint(['city_id'], ['cities.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['role_id'], ['roles.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('city_id', 'role_id'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_index('ix_role_demand_role', 'role_demand', ['role_id'], unique=False)
    op.create_table('role_keywords',
    sa.Column('role_id', sa.String(length=64), nullable=False),
    sa.Column('lang', sa.String(length=2), nullable=False),
    sa.Column('keyword', sa.String(length=191), nullable=False),
    sa.ForeignKeyConstraint(['role_id'], ['roles.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('role_id', 'lang', 'keyword'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_table('role_skills',
    sa.Column('role_id', sa.String(length=64), nullable=False),
    sa.Column('skill_id', sa.String(length=64), nullable=False),
    sa.Column('importance', sa.String(length=8), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['role_id'], ['roles.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['skill_id'], ['skills.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('role_id', 'skill_id'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_index('ix_role_skills_skill', 'role_skills', ['skill_id'], unique=False)
    op.create_table('skill_demand',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('city_id', sa.String(length=64), nullable=False),
    sa.Column('role_id', sa.String(length=64), nullable=False),
    sa.Column('skill_id', sa.String(length=64), nullable=False),
    sa.Column('postings_with_skill', sa.Integer(), nullable=False),
    sa.Column('postings_total', sa.Integer(), nullable=False),
    sa.Column('share', sa.Float(), nullable=False),
    sa.Column('window_start', sa.Date(), nullable=False),
    sa.Column('window_end', sa.Date(), nullable=False),
    sa.ForeignKeyConstraint(['city_id'], ['cities.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['role_id'], ['roles.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['skill_id'], ['skills.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('city_id', 'role_id', 'skill_id', name='uq_skill_demand_city_role_skill'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_index('ix_skill_demand_role', 'skill_demand', ['role_id'], unique=False)
    op.create_table('users',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('contact_kind', sa.String(length=8), nullable=False),
    sa.Column('contact_value', sa.String(length=191), nullable=False),
    sa.Column('year_of_birth', sa.Integer(), nullable=False),
    sa.Column('consent_status', sa.String(length=16), nullable=False),
    sa.Column('parent_phone', sa.String(length=32), nullable=True),
    sa.Column('selected_role_id', sa.String(length=64), nullable=True),
    sa.Column('reminders_on', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
    sa.ForeignKeyConstraint(['selected_role_id'], ['roles.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('contact_kind', 'contact_value', name='uq_users_contact'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_table('course_progress',
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('course_id', sa.String(length=191), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('stop_reason', sa.String(length=16), nullable=True),
    sa.Column('certificate_url', sa.Text(), nullable=True),
    sa.Column('last_checkin_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['course_id'], ['courses.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', 'course_id'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_index('ix_course_progress_course', 'course_progress', ['course_id'], unique=False)
    op.create_table('outcomes',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('got_interview', sa.Boolean(), nullable=False),
    sa.Column('got_job', sa.Boolean(), nullable=False),
    sa.Column('role_id', sa.String(length=64), nullable=True),
    sa.Column('other_role', sa.String(length=255), nullable=True),
    sa.Column('monthly_salary_inr', sa.Integer(), nullable=True),
    sa.Column('submitted_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
    sa.ForeignKeyConstraint(['role_id'], ['roles.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )
    op.create_index('ix_outcomes_user', 'outcomes', ['user_id'], unique=False)
    op.create_table('user_answers',
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('answers', sa.JSON(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_0900_ai_ci',
    mysql_engine='InnoDB'
    )



def downgrade() -> None:

    op.drop_table('user_answers')
    op.drop_index('ix_outcomes_user', table_name='outcomes')
    op.drop_table('outcomes')
    op.drop_index('ix_course_progress_course', table_name='course_progress')
    op.drop_table('course_progress')
    op.drop_table('users')
    op.drop_index('ix_skill_demand_role', table_name='skill_demand')
    op.drop_table('skill_demand')
    op.drop_index('ix_role_skills_skill', table_name='role_skills')
    op.drop_table('role_skills')
    op.drop_table('role_keywords')
    op.drop_index('ix_role_demand_role', table_name='role_demand')
    op.drop_table('role_demand')
    op.drop_index('ix_skill_prereq_prereq', table_name='skill_prerequisites')
    op.drop_table('skill_prerequisites')
    op.drop_index('ix_roles_field', table_name='roles')
    op.drop_table('roles')
    op.drop_index('ix_course_skills_skill', table_name='course_skills')
    op.drop_table('course_skills')
    op.drop_index('ix_course_prereq_prereq', table_name='course_prerequisites')
    op.drop_table('course_prerequisites')
    op.drop_index('ix_course_fields_field', table_name='course_fields')
    op.drop_table('course_fields')
    op.drop_index('ix_skills_onboarding', table_name='skills')
    op.drop_table('skills')
    op.drop_table('fields')
    op.drop_index('ix_data_loads_kind', table_name='data_loads')
    op.drop_table('data_loads')
    op.drop_index('ix_courses_url_hash', table_name='courses')
    op.drop_index('ix_courses_source', table_name='courses')
    op.drop_index('ix_courses_recommendable', table_name='courses')
    op.drop_table('courses')
    op.drop_index('ix_cities_state', table_name='cities')
    op.drop_table('cities')

