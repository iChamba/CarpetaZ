-- CarpetaZ: esquema de la base de datos SQLite (APP_DATA_DIR/documentos.sqlite3)
-- Generado el 1/12/2026 ejecutando initialize_db() de database.py sobre una base vacía.
-- La aplicación crea y actualiza este esquema sola al arrancar (initialize_db): agrega
-- tablas y columnas nuevas sin borrar datos. Este archivo es la referencia del esquema
-- para IT; no hace falta ejecutarlo a mano. Al arrancar sobre una base vacía, la
-- aplicación también carga los cinco flujos de trámite predefinidos (workflow_definitions,
-- workflow_stages, workflow_transitions).
-- Modo de diario: WAL (PRAGMA journal_mode=WAL), synchronous=NORMAL.

CREATE TABLE certificate_import_cache (root TEXT NOT NULL, path TEXT NOT NULL, size INTEGER NOT NULL, modified_ns INTEGER NOT NULL, parser_version INTEGER NOT NULL, outcome TEXT NOT NULL CHECK(outcome IN ('certificate', 'other', 'without_text')), PRIMARY KEY(root, path));

CREATE TABLE entity_license_import_cache (path TEXT PRIMARY KEY, size INTEGER NOT NULL, modified_ns INTEGER NOT NULL, outcome TEXT NOT NULL CHECK(outcome IN ('license', 'without_text', 'without_license')));

CREATE TABLE entity_licenses (source_path TEXT PRIMARY KEY, created_at TEXT NOT NULL, license_number TEXT NOT NULL, representative TEXT NOT NULL DEFAULT '', authorization_number TEXT NOT NULL DEFAULT '', issue_date TEXT NOT NULL DEFAULT '', expiry_date TEXT NOT NULL DEFAULT '', technical_tables TEXT);

CREATE TABLE entity_profile_events (id INTEGER PRIMARY KEY, profile_id INTEGER NOT NULL REFERENCES entity_profiles(id), actor_id INTEGER NOT NULL REFERENCES workflow_users(id), action TEXT NOT NULL, created_at TEXT NOT NULL, details TEXT NOT NULL DEFAULT '{}');

CREATE TABLE entity_profiles (id INTEGER PRIMARY KEY, entity_key TEXT NOT NULL UNIQUE, entity_name TEXT NOT NULL, rut TEXT NOT NULL DEFAULT '', address TEXT NOT NULL DEFAULT '', city TEXT NOT NULL DEFAULT '', department TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '', email TEXT NOT NULL DEFAULT '', contact_details TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '', version INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL DEFAULT '', updated_by INTEGER REFERENCES workflow_users(id));

CREATE TABLE extracted_records (id INTEGER PRIMARY KEY, source_path TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL, first_name TEXT NOT NULL DEFAULT '', last_name TEXT NOT NULL DEFAULT '', identity_number TEXT NOT NULL DEFAULT '', authorization_number TEXT NOT NULL DEFAULT '', practice TEXT NOT NULL DEFAULT '', issue_date TEXT NOT NULL DEFAULT '', expiry_date TEXT NOT NULL DEFAULT '', equipment TEXT NOT NULL DEFAULT '', is_authorization_certificate INTEGER NOT NULL DEFAULT 0, needs_review INTEGER NOT NULL DEFAULT 1);

CREATE TABLE file_catalog (root TEXT NOT NULL, path TEXT NOT NULL, name TEXT NOT NULL, extension TEXT NOT NULL, owner TEXT NOT NULL DEFAULT '', size INTEGER NOT NULL, modified_ns INTEGER NOT NULL, created_ns INTEGER NOT NULL DEFAULT 0, is_authorization_certificate INTEGER NOT NULL DEFAULT 0, scan_id TEXT NOT NULL, PRIMARY KEY(root, path));

CREATE TABLE file_catalog_state (root TEXT PRIMARY KEY, last_success TEXT NOT NULL, file_count INTEGER NOT NULL);

CREATE TABLE inspection_events (id INTEGER PRIMARY KEY, inspection_id INTEGER NOT NULL REFERENCES inspections(id), actor_id INTEGER NOT NULL REFERENCES workflow_users(id), action TEXT NOT NULL, comment TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, from_stage TEXT NOT NULL DEFAULT '', to_stage TEXT NOT NULL DEFAULT '', details TEXT NOT NULL DEFAULT '{}');

CREATE TABLE inspection_requirements (id INTEGER PRIMARY KEY, inspection_id INTEGER NOT NULL REFERENCES inspections(id), text TEXT NOT NULL, due_date TEXT NOT NULL, created_by INTEGER NOT NULL REFERENCES workflow_users(id), created_at TEXT NOT NULL, resolved_at TEXT NOT NULL DEFAULT '', resolved_by INTEGER REFERENCES workflow_users(id));

CREATE TABLE inspections (id INTEGER PRIMARY KEY, inspector_id INTEGER REFERENCES workflow_users(id), created_by INTEGER NOT NULL REFERENCES workflow_users(id), created_at TEXT NOT NULL, application_date TEXT NOT NULL DEFAULT '', case_number TEXT NOT NULL DEFAULT '', company_name TEXT NOT NULL DEFAULT '', rut TEXT NOT NULL DEFAULT '', request_type TEXT NOT NULL DEFAULT '', inspection_type TEXT NOT NULL DEFAULT '', practice TEXT NOT NULL DEFAULT '', equipment_model TEXT NOT NULL DEFAULT '', contact_details TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '', address TEXT NOT NULL DEFAULT '', city TEXT NOT NULL DEFAULT '', email TEXT NOT NULL DEFAULT '', stage TEXT NOT NULL DEFAULT 'assignment', version INTEGER NOT NULL DEFAULT 0, scheduled_date TEXT NOT NULL DEFAULT '', scheduled_time TEXT NOT NULL DEFAULT '', scheduled_place TEXT NOT NULL DEFAULT '', pre_checklist TEXT NOT NULL DEFAULT '[]', post_checklist TEXT NOT NULL DEFAULT '[]', updated_at TEXT NOT NULL DEFAULT '', second_inspector_id INTEGER REFERENCES workflow_users(id), entity_name TEXT NOT NULL DEFAULT '', locomotion TEXT NOT NULL DEFAULT '', driver_status TEXT NOT NULL DEFAULT '', driver_name TEXT NOT NULL DEFAULT '', send_mail_saved INTEGER NOT NULL DEFAULT 0, next_inspection_date TEXT NOT NULL DEFAULT '', aris_not_applicable INTEGER NOT NULL DEFAULT 0, departure_time TEXT NOT NULL DEFAULT '', arrival_time TEXT NOT NULL DEFAULT '', planning_item_id INTEGER REFERENCES planning_items(id));

CREATE TABLE planning_events (id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL REFERENCES planning_items(id), actor_id INTEGER NOT NULL REFERENCES workflow_users(id), action TEXT NOT NULL, created_at TEXT NOT NULL, details TEXT NOT NULL DEFAULT '{}');

CREATE TABLE planning_items (id INTEGER PRIMARY KEY, item_key TEXT NOT NULL UNIQUE, sheet_institution TEXT NOT NULL DEFAULT '', sheet_practice TEXT NOT NULL DEFAULT '', sheet_department TEXT NOT NULL DEFAULT '', sheet_last_inspection TEXT NOT NULL DEFAULT '', sheet_next_inspection TEXT NOT NULL DEFAULT '', sheet_equipment_count INTEGER NOT NULL DEFAULT 0, categories TEXT NOT NULL DEFAULT '[]', sources TEXT NOT NULL DEFAULT '[]', in_sheets INTEGER NOT NULL DEFAULT 1, manual_institution TEXT, manual_practice TEXT, manual_department TEXT, manual_last_inspection TEXT, manual_next_inspection TEXT, notes TEXT NOT NULL DEFAULT '', version INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL DEFAULT '', sheet_synced_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT '', updated_by INTEGER REFERENCES workflow_users(id), entity_name TEXT NOT NULL DEFAULT '');

CREATE TABLE planning_sync (id INTEGER PRIMARY KEY CHECK (id = 1), synced_at TEXT NOT NULL, synced_by INTEGER REFERENCES workflow_users(id), files TEXT NOT NULL DEFAULT '[]', errors TEXT NOT NULL DEFAULT '[]', root TEXT NOT NULL DEFAULT '', root_exists INTEGER NOT NULL DEFAULT 0, parser_version INTEGER NOT NULL DEFAULT 0);

CREATE TABLE workflow_case_application_data (case_id INTEGER PRIMARY KEY REFERENCES workflow_cases(id) ON DELETE CASCADE, application_date TEXT NOT NULL, form_number TEXT NOT NULL, short_code TEXT NOT NULL, first_name TEXT NOT NULL, last_name TEXT NOT NULL, identity_number TEXT NOT NULL, profession TEXT NOT NULL, practice TEXT NOT NULL, workplace TEXT NOT NULL, email TEXT NOT NULL, assigned_code TEXT NOT NULL, digital_signature INTEGER NOT NULL CHECK(digital_signature IN (0, 1)));

CREATE TABLE workflow_case_entity_data (case_id INTEGER PRIMARY KEY REFERENCES workflow_cases(id) ON DELETE CASCADE, application_date TEXT NOT NULL, form_number TEXT NOT NULL, company_name TEXT NOT NULL, practice TEXT NOT NULL, code TEXT NOT NULL, digital_signature INTEGER NOT NULL CHECK(digital_signature IN (0, 1)), linked_entity_name TEXT NOT NULL DEFAULT '');

CREATE TABLE workflow_case_stage_assignments (case_id INTEGER NOT NULL, stage_id INTEGER NOT NULL, user_id INTEGER, group_id INTEGER, PRIMARY KEY(case_id, stage_id));

CREATE TABLE workflow_cases (id INTEGER PRIMARY KEY, workflow_id INTEGER NOT NULL, workflow_version INTEGER NOT NULL, title TEXT NOT NULL, reference TEXT NOT NULL DEFAULT '', description TEXT NOT NULL DEFAULT '', request_type TEXT NOT NULL DEFAULT '', linked_user_name TEXT NOT NULL DEFAULT '', linked_document_path TEXT NOT NULL DEFAULT '', current_stage_id INTEGER NOT NULL, assigned_user_id INTEGER, assigned_group_id INTEGER, claimed_by_user_id INTEGER, status TEXT NOT NULL CHECK(status IN ('active', 'completed')), created_by INTEGER NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, entered_stage_at TEXT NOT NULL, completed_at TEXT, delivered_at TEXT, delivered_by INTEGER, delivery_method TEXT);

CREATE TABLE workflow_definitions (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, description TEXT NOT NULL DEFAULT '', version INTEGER NOT NULL DEFAULT 1, active INTEGER NOT NULL DEFAULT 1, created_by INTEGER, created_at TEXT NOT NULL);

CREATE TABLE workflow_entity_types (workflow_id INTEGER PRIMARY KEY REFERENCES workflow_definitions(id));

CREATE TABLE workflow_events (id INTEGER PRIMARY KEY, case_id INTEGER NOT NULL, actor_id INTEGER NOT NULL, event_type TEXT NOT NULL, from_stage_id INTEGER, to_stage_id INTEGER, from_assigned_user_id INTEGER, from_assigned_group_id INTEGER, to_assigned_user_id INTEGER, to_assigned_group_id INTEGER, comment TEXT NOT NULL DEFAULT '', duration_seconds INTEGER, created_at TEXT NOT NULL);

CREATE TABLE workflow_group_members (group_id INTEGER NOT NULL, user_id INTEGER NOT NULL, PRIMARY KEY(group_id, user_id));

CREATE TABLE workflow_groups (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, created_at TEXT NOT NULL);

CREATE TABLE workflow_sessions (token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires_at TEXT NOT NULL);

CREATE TABLE workflow_stages (id INTEGER PRIMARY KEY, workflow_id INTEGER NOT NULL, stage_key TEXT NOT NULL, name TEXT NOT NULL, position INTEGER NOT NULL, default_assignee_user_id INTEGER, default_assignee_group_id INTEGER, UNIQUE(workflow_id, stage_key), UNIQUE(workflow_id, position));

CREATE TABLE workflow_transitions (id INTEGER PRIMARY KEY, workflow_id INTEGER NOT NULL, from_stage_id INTEGER NOT NULL, to_stage_id INTEGER NOT NULL, label TEXT NOT NULL, UNIQUE(from_stage_id, to_stage_id, label));

CREATE TABLE workflow_users (id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE, display_name TEXT NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin', 'user')), workflow_role TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL);

CREATE INDEX idx_entity_profile_events ON entity_profile_events(profile_id, id);

CREATE INDEX idx_file_catalog_extension ON file_catalog(root, extension, path);

CREATE INDEX idx_file_catalog_owner ON file_catalog(root, owner, path);

CREATE INDEX idx_inspection_events_inspection ON inspection_events(inspection_id, id);

CREATE INDEX idx_inspection_requirements_inspection ON inspection_requirements(inspection_id);

CREATE INDEX idx_inspections_inspector ON inspections(inspector_id);

CREATE INDEX idx_inspections_planning_item ON inspections(planning_item_id);

CREATE INDEX idx_inspections_second_inspector ON inspections(second_inspector_id);

CREATE INDEX idx_planning_events_item ON planning_events(item_id, id);

CREATE INDEX idx_planning_items_entity ON planning_items(entity_name);

CREATE INDEX idx_workflow_cases_status ON workflow_cases(status, updated_at DESC);

CREATE INDEX idx_workflow_events_case ON workflow_events(case_id, id);
