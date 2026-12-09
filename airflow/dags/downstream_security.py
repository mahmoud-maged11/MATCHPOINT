"""Fail-closed PostgreSQL privilege checks for downstream execution."""


class DownstreamSecurityError(RuntimeError):
    pass


def require(condition, reason):
    if not condition:
        raise DownstreamSecurityError(reason)


def verify_warehouse_privileges(connection, expected_database, purpose):
    require(
        purpose in {"transformation", "loader"},
        "INVALID_SECURITY_PURPOSE",
    )

    expected_role = (
        "matchpoint_transformation"
        if purpose == "transformation"
        else "matchpoint_serving"
    )

    with connection.cursor() as cur:
        cur.execute("""
            SELECT current_database(), current_user, session_user,
                   current_setting('transaction_read_only')
        """)
        database, role, login, read_only = cur.fetchone()

        require(database == expected_database, "WRONG_DATABASE")
        require(role == expected_role, "WRONG_EFFECTIVE_ROLE")
        require(login != role, "DEDICATED_LOGIN_REQUIRED")
        require(read_only == "on", "READ_ONLY_AUDIT_REQUIRED")

        cur.execute("""
            SELECT COUNT(*)
            FROM pg_roles
            WHERE rolname IN (current_user, session_user)
              AND (rolsuper OR rolcreatedb OR rolcreaterole
                   OR rolreplication OR rolbypassrls)
        """)
        require(cur.fetchone()[0] == 0, "UNSAFE_ROLE_ATTRIBUTES")

        cur.execute("""
            SELECT n.nspname, c.relname,
                   has_table_privilege(c.oid, 'SELECT'),
                   has_table_privilege(c.oid, 'INSERT')
                   OR has_table_privilege(c.oid, 'UPDATE')
                   OR has_table_privilege(c.oid, 'DELETE')
                   OR has_table_privilege(c.oid, 'TRUNCATE'),
                   has_any_column_privilege(c.oid, 'SELECT'),
                   has_any_column_privilege(c.oid, 'INSERT')
                   OR has_any_column_privilege(c.oid, 'UPDATE'),
                   pg_get_userbyid(c.relowner)
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname IN ('bronze', 'silver', 'gold')
              AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
        """)

        counts = {"bronze": 0, "silver": 0, "gold": 0}

        for schema, name, readable, writable, col_read, col_write, owner in cur.fetchall():
            counts[schema] += 1

            if purpose == "loader":
                require(not writable and not col_write, "LOADER_WRITE_PRIVILEGE")
                require(owner not in {role, login}, "LOADER_OWNERSHIP")

                if schema == "gold":
                    require(readable, "GOLD_READ_PRIVILEGE_MISSING")
                else:
                    require(not readable and not col_read, "LOADER_RESTRICTED_READ")

            elif schema == "bronze":
                require(readable, "BRONZE_READ_PRIVILEGE_MISSING")
                require(not writable and not col_write, "TRANSFORMATION_BRONZE_WRITE")
                require(owner not in {role, login}, "TRANSFORMATION_BRONZE_OWNERSHIP")

            else:
                require(owner == expected_role, "MODEL_OWNERSHIP_MISMATCH")

        require(counts["bronze"] > 0, "BRONZE_RELATIONS_MISSING")
        require(counts["silver"] > 0, "SILVER_RELATIONS_MISSING")
        require(counts["gold"] == 20, "GOLD_RELATION_COUNT_MISMATCH")

        for schema in counts:
            cur.execute("""
                SELECT has_schema_privilege(%s, 'USAGE'),
                       has_schema_privilege(%s, 'CREATE')
            """, (schema, schema))

            usage, create = cur.fetchone()

            if purpose == "loader":
                require(not create, "LOADER_SCHEMA_CREATE")
                if schema == "gold":
                    require(usage, "GOLD_SCHEMA_USAGE_MISSING")
            elif schema == "bronze":
                require(usage and not create, "UNSAFE_BRONZE_SCHEMA_PRIVILEGES")
            else:
                require(usage and create, "MODEL_SCHEMA_PRIVILEGES_MISSING")

    return counts


def verify_runtime_identity(environment, expected_database, purpose):
    import psycopg

    keys = (
        ("POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB",
         "POSTGRES_USER", "POSTGRES_PASSWORD")
        if purpose == "transformation"
        else ("PG_HOST", "PG_PORT", "PG_DATABASE",
              "PG_USER", "PG_PASSWORD")
    )

    require(
        all(environment.get(key) for key in keys),
        "SECURITY_CONFIGURATION_INCOMPLETE",
    )

    host, port, database, user, password = (
        environment[key] for key in keys
    )

    require(database == expected_database, "WRONG_CONFIGURED_DATABASE")

    try:
        with psycopg.connect(
            host=host,
            port=port,
            dbname=database,
            user=user,
            password=password,
            connect_timeout=10,
            options="-c default_transaction_read_only=on",
        ) as connection:
            return verify_warehouse_privileges(
                connection, expected_database, purpose
            )
    except DownstreamSecurityError:
        raise
    except Exception:
        raise DownstreamSecurityError(
            "SECURITY_CONNECTION_OR_QUERY_FAILED"
        ) from None
