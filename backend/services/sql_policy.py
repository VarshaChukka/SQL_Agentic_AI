"""Validate a single PostgreSQL read query before sending it to the server."""
from pglast import ast, parse_sql
from pglast.parser import ParseError
from pglast.visitors import Visitor


class _ReadOnly(Visitor):
    def visit_FuncCall(self, ancestors, node):
        # PostgreSQL's read-only transaction mode governs database writes.
        # Also reject explicit calls to file, session-control and external I/O routines.
        name = node.funcname[-1].sval.lower()
        restricted = {"set_config", "setval", "nextval", "pg_notify", "pg_cancel_backend",
                      "pg_terminate_backend", "pg_reload_conf", "pg_rotate_logfile",
                      "pg_log_backend_memory_contexts", "loimport", "loexport", "lo_import",
                      "lo_export", "loread", "lowrite", "lo_get", "lo_put"}
        if name in restricted or name.startswith(("pg_read_", "pg_ls_", "pg_advisory_",
                                                  "pg_try_advisory_", "dblink", "pg_stat_reset",
                                                  "pg_backup_", "pg_wal_replay_")):
            raise ValueError("This function is restricted in the SQL workbench.")

    def visit_CommonTableExpr(self, ancestors, node):
        if not isinstance(node.ctequery, ast.SelectStmt):
            raise ValueError("Only read-only common table expressions are allowed.")

    def visit_SelectStmt(self, ancestors, node):
        if node.intoClause or node.lockingClause:
            raise ValueError("Only read-only SELECT statements are allowed.")


def validate_select(sql):
    try:
        statements = parse_sql(sql)
    except ParseError as exc:
        raise ValueError(f"Invalid PostgreSQL syntax: {exc}") from exc
    if len(statements) != 1 or not isinstance(statements[0].stmt, ast.SelectStmt):
        raise ValueError("Provide one read-only SELECT statement.")
    statement = statements[0].stmt
    _ReadOnly()(statement)
    return statement
