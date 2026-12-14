"""
Schema service — reads table structure, columns, indexes from PostgreSQL.
The agent calls this to understand the database before writing SQL.
"""
from services import db


async def get_full_schema(table_name: str = None) -> dict:
    """
    Returns schema info the agent needs to write correct SQL.
    If table_name given → single table. Otherwise → all tables.

    Returns:
    {
      "tables": {
        "users": {
          "columns": [{"name": "id", "type": "integer", "nullable": false, "primary_key": true}],
          "foreign_keys": [{"column": "user_id", "references": "users.id"}]
        }
      }
    }
    """
    if db.pool is None:
        raise RuntimeError("Database pool not initialised.")

    async with db.pool.acquire() as conn:
        # Get columns
        column_query = """
            SELECT
                c.table_name,
                c.column_name,
                c.data_type,
                c.is_nullable,
                c.column_default,
                CASE WHEN pk.column_name IS NOT NULL THEN true ELSE false END AS is_primary_key
            FROM information_schema.columns c
            LEFT JOIN (
                SELECT kcu.table_name, kcu.column_name
                FROM information_schema.table_constraints tc
                JOIN information_schema.key_column_usage kcu
                    ON tc.constraint_name = kcu.constraint_name
                    AND tc.table_name = kcu.table_name AND tc.table_schema = kcu.table_schema
                    AND tc.constraint_schema = kcu.constraint_schema
                WHERE tc.constraint_type = 'PRIMARY KEY' AND tc.table_schema = 'public'
            ) pk ON c.table_name = pk.table_name AND c.column_name = pk.column_name
            WHERE c.table_schema = 'public'
            AND ($1::text IS NULL OR c.table_name = $1)
            ORDER BY c.table_name, c.ordinal_position
        """
        columns = await conn.fetch(column_query, table_name)

        # Get foreign keys
        fk_query = """
            SELECT src.relname AS table_name, col.attname AS column_name,
                   dst.relname AS foreign_table, ref.attname AS foreign_column
            FROM pg_constraint fk
            JOIN pg_class src ON src.oid = fk.conrelid
            JOIN pg_namespace ns ON ns.oid = src.relnamespace
            JOIN pg_class dst ON dst.oid = fk.confrelid
            JOIN pg_namespace dest_ns ON dest_ns.oid = dst.relnamespace AND dest_ns.nspname = 'public'
            CROSS JOIN LATERAL unnest(fk.conkey, fk.confkey) AS k(local_num, foreign_num)
            JOIN pg_attribute col ON col.attrelid = src.oid AND col.attnum = k.local_num
            JOIN pg_attribute ref ON ref.attrelid = dst.oid AND ref.attnum = k.foreign_num
            WHERE fk.contype = 'f' AND ns.nspname = 'public'
              AND has_column_privilege(src.oid, col.attnum, 'SELECT')
              AND has_column_privilege(dst.oid, ref.attnum, 'SELECT')
            AND ($1::text IS NULL OR src.relname = $1)
        """
        fk_records = await conn.fetch(fk_query, table_name)

        # Build foreign key map
        fk_map: dict = {}
        for fk in fk_records:
            t = fk["table_name"]
            if t not in fk_map:
                fk_map[t] = []
            fk_map[t].append({
                "column": fk["column_name"],
                "references": f"{fk['foreign_table']}.{fk['foreign_column']}"
            })

        # Build schema dict
        schema: dict = {"tables": {}}
        for col in columns:
            t = col["table_name"]
            if t not in schema["tables"]:
                schema["tables"][t] = {
                    "columns": [],
                    "foreign_keys": fk_map.get(t, [])
                }
            schema["tables"][t]["columns"].append({
                "name": col["column_name"],
                "type": col["data_type"],
                "nullable": col["is_nullable"] == "YES",
                "primary_key": col["is_primary_key"],
                "default": col["column_default"],
            })

        return schema


async def get_table_indexes(table_name: str) -> list:
    """
    Returns all indexes on a table.
    Agent uses this to check if a missing index already exists
    before suggesting CREATE INDEX.
    """
    if db.pool is None:
        raise RuntimeError("Database pool not initialised.")

    async with db.pool.acquire() as conn:
        query = """
            SELECT
                i.relname AS index_name,
                ix.indisunique AS is_unique,
                ix.indisprimary AS is_primary,
                ARRAY(SELECT pg_get_indexdef(i.oid, position, true)
                      FROM generate_series(1, ix.indnkeyatts) AS position
                      ORDER BY position) AS columns,
                (SELECT attname FROM pg_attribute
                 WHERE attrelid = t.oid AND attnum = ix.indkey[0]) AS leading_column,
                ARRAY(SELECT a.attname FROM unnest(ix.indkey) WITH ORDINALITY AS k(num, pos)
                      LEFT JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = k.num
                      WHERE k.pos <= ix.indnkeyatts ORDER BY k.pos) AS key_columns,
                pg_get_indexdef(i.oid) AS definition,
                pg_get_expr(ix.indpred, ix.indrelid) AS predicate
            FROM pg_class t
            JOIN pg_namespace ns ON ns.oid = t.relnamespace
            JOIN pg_index ix ON t.oid = ix.indrelid
            JOIN pg_class i ON i.oid = ix.indexrelid
            WHERE ns.nspname = 'public' AND t.relname = $1
              AND t.relkind IN ('r', 'p')
            ORDER BY i.relname
        """
        records = await conn.fetch(query, table_name)

        return [
            {
                "name": r["index_name"],
                "columns": list(r["columns"]),
                "key_columns": list(r["key_columns"]),
                "leading_column": r["leading_column"],
                "definition": r["definition"],
                "predicate": r["predicate"],
                "unique": r["is_unique"],
                "primary": r["is_primary"],
            }
            for r in records
        ]
