"""Build optimization findings from the original statement and database evidence."""
from pglast import ast, enums
from pglast.stream import RawStream
from copy import deepcopy


from services.report_language import report_text


def quote_ident(value):
    return '"' + value.replace('"', '""') + '"'


def filter_columns(statement):
    """Return equality columns first, followed by at most one range column."""
    sources = statement.fromClause or ()
    if statement.withClause or len(sources) != 1 or not isinstance(sources[0], ast.RangeVar):
        return None
    source = sources[0]
    if source.schemaname not in (None, "public") or (source.alias and source.alias.colnames):
        return None
    condition = statement.whereClause
    terms = (condition,)
    if isinstance(condition, ast.BoolExpr) and condition.boolop == enums.BoolExprType.AND_EXPR:
        terms = condition.args
    equal, ranges = [], []
    for term in terms:
        if not isinstance(term, ast.A_Expr) or term.kind != enums.A_Expr_Kind.AEXPR_OP or len(term.name) != 1:
            return None
        operator = term.name[0].sval
        if operator not in ("=", "<", ">", "<=", ">="):
            return None
        column, value = term.lexpr, term.rexpr
        if isinstance(column, ast.A_Const):
            column, value = value, column
        if not isinstance(column, ast.ColumnRef) or not isinstance(value, ast.A_Const) or value.isnull:
            return None
        if not all(isinstance(part, ast.String) for part in column.fields):
            return None
        name = column.fields[-1].sval
        keys = equal if operator == "=" else ranges
        if name not in keys:
            keys.append(name)
    ranges = [name for name in ranges if name not in equal]
    if len(ranges) > 1:
        return None
    return source.relname, equal, ranges


def existence_rewrite(statement):
    """COUNT(*) compared with zero over one relation, with no grouping or row modifiers."""
    if any(getattr(statement, field) for field in (
        "withClause", "distinctClause", "groupClause", "havingClause", "windowClause",
        "sortClause", "limitOffset", "limitCount", "larg", "rarg", "lockingClause", "intoClause"
    )):
        return None
    if len(statement.targetList or ()) != 1 or len(statement.fromClause or ()) != 1:
        return None
    table = statement.fromClause[0]
    if not isinstance(table, ast.RangeVar) or table.schemaname not in (None, "public"):
        return None
    if table.alias and table.alias.colnames:
        return None
    # Restrict predicates to scalar integer comparisons. Confirm column types in the catalog.
    key = filter_columns(statement)
    if statement.whereClause:
        if not key:
            return None
        condition = statement.whereClause
        for term in condition.args if isinstance(condition, ast.BoolExpr) else (condition,):
            literal = term.lexpr if isinstance(term.lexpr, ast.A_Const) else term.rexpr
            if not isinstance(literal.val, ast.Integer):
                return None
    target = statement.targetList[0]
    cmp = target.val
    if not isinstance(cmp, ast.A_Expr) or cmp.kind != enums.A_Expr_Kind.AEXPR_OP or len(cmp.name) != 1:
        return None
    fn, zero = cmp.lexpr, cmp.rexpr
    if not isinstance(fn, ast.FuncCall) or fn.agg_filter or fn.over or fn.agg_order or fn.agg_distinct:
        return None
    if not fn.agg_star:
        return None
    if tuple(n.sval for n in fn.funcname) not in (("count",), ("pg_catalog", "count")):
        return None
    if not isinstance(zero, ast.A_Const) or not isinstance(zero.val, ast.Integer):
        return None
    op = cmp.name[0].sval
    forms = {(">", 0): "EXISTS", ("<>", 0): "EXISTS", (">=", 1): "EXISTS",
             ("=", 0): "NOT EXISTS", ("<=", 0): "NOT EXISTS", ("<", 1): "NOT EXISTS"}
    prefix = forms.get((op, zero.val.ival))
    if prefix is None:
        return None
    inner = ast.SelectStmt(targetList=(ast.ResTarget(val=ast.A_Const(val=ast.Integer(ival=1))),),
                           fromClause=statement.fromClause, whereClause=statement.whereClause)
    sql = f"SELECT {prefix} ({RawStream()(inner)}) AS {quote_ident(target.name or '?column?')}"
    relation = ".".join(quote_ident(n) for n in (table.schemaname, table.relname) if n is not None)
    return sql, relation, key[1] + key[2] if key else []


def distinct_exists_rewrite(statement):
    """EXISTS depends only on presence. Limit eligibility to a plain integer projection."""
    if any(getattr(statement, field) for field in statement if field not in {"targetList", "op", "limitOption"}):
        return None
    if len(statement.targetList or ()) != 1:
        return None
    target = statement.targetList[0]
    link = target.val
    if not isinstance(link, ast.SubLink) or link.subLinkType != enums.SubLinkType.EXISTS_SUBLINK:
        return None
    inner = link.subselect
    if any(getattr(inner, key) for key in ("withClause", "groupClause", "havingClause", "windowClause",
           "limitOffset", "limitCount", "larg", "rarg", "lockingClause", "intoClause", "whereClause",
           "sortClause")):
        return None
    if inner.distinctClause != (None,) or len(inner.fromClause or ()) != 1 or len(inner.targetList or ()) != 1:
        return None
    table, column = inner.fromClause[0], inner.targetList[0].val
    if (not isinstance(table, ast.RangeVar) or table.schemaname not in (None, "public") or table.alias
            or not isinstance(column, ast.ColumnRef) or len(column.fields) != 1
            or not isinstance(column.fields[0], ast.String)):
        return None
    rewritten = deepcopy(statement)
    rewritten.targetList[0].val.subselect.distinctClause = None
    relation = ".".join(quote_ident(n) for n in (table.schemaname, table.relname) if n is not None)
    return RawStream()(rewritten), relation, [column.fields[0].sval]


def integer_predicate_rewrite(statement):
    """Expose an indexed integer column in a simple predicate of the form column + 0 OP literal."""
    allowed = {"targetList","fromClause","whereClause","sortClause","op","limitOption"}
    if any(getattr(statement, field) for field in statement if field not in allowed):
        return None
    if len(statement.fromClause or ()) != 1 or not 1 <= len(statement.targetList or ()) <= 16:
        return None
    table = statement.fromClause[0]
    if not isinstance(table, ast.RangeVar) or table.alias or table.schemaname not in (None,"public"):
        return None
    def plain_column(node):
        if isinstance(node, ast.ColumnRef) and len(node.fields)==1 and isinstance(node.fields[0],ast.String):
            return node.fields[0].sval
        return None
    def operator(node):
        if isinstance(node,ast.A_Expr) and node.kind == enums.A_Expr_Kind.AEXPR_OP and len(node.name)==1:
            return node.name[0].sval
        return None
    def integer(node):
        return node.val.ival if isinstance(node,ast.A_Const) and isinstance(node.val,ast.Integer) else None
    condition = statement.whereClause
    if operator(condition) not in {"=", "<", "<=", ">", ">="} or integer(condition.rexpr) is None:
        return None
    addition = condition.lexpr
    if operator(addition) != "+" or integer(addition.rexpr) != 0:
        return None
    columns = [plain_column(target.val) for target in statement.targetList]
    columns.append(plain_column(addition.lexpr))
    for order in statement.sortClause or ():
        if order.useOp:
            return None
        columns.append(plain_column(order.node))
    if None in columns:
        return None
    rewritten = deepcopy(statement)
    rewritten.whereClause.lexpr = rewritten.whereClause.lexpr.lexpr
    relation = ".".join(quote_ident(n) for n in (table.schemaname,table.relname) if n is not None)
    return RawStream()(rewritten), relation, list(dict.fromkeys(columns))


def optimization_report(sql, statement, plan, indexes, verification=None):
    notes = []
    scans = []
    public_scans = set()
    broad_scans = set()
    pending = [plan[0]["Plan"]] if plan and plan[0].get("Plan") else []
    while pending:
        node = pending.pop()
        if node.get("Node Type") == "Seq Scan":
            scans.append(node.get("Relation Name"))
            if node.get("Schema") == "public":
                public_scans.add(node.get("Relation Name"))
                retained, removed = node.get("Actual Rows"), node.get("Rows Removed by Filter")
                if isinstance(retained, (int,float)) and isinstance(removed, (int,float)):
                    if retained + removed >= 100 and retained >= .5 * (retained + removed):
                        broad_scans.add(node.get("Relation Name"))
        pending.extend(node.get("Plans", []))
    if scans:
        notes.append(report_text("Sequential scans observed on {}.",", ".join(str(name) for name in scans)))
    if plan and isinstance(plan[0].get("Execution Time"), (int, float)):
        notes.append(report_text("Measured execution time for the original SQL: {} ms.",plan[0]["Execution Time"]))
    else:
        notes.append(report_text("Execution timing unavailable."))
    advice = report_text("No index recommendation established from this plan.")
    key = filter_columns(statement)
    if key and key[0] in public_scans:
        table, equal, ranges = key
        columns = equal + ranges
        if table in broad_scans:
            advice = report_text("The scan retained at least half the examined rows. Check representative filter selectivity before adding an index.")
        elif indexes is None:
            advice = report_text("Existing indexes could not be verified.")
        elif any(covers_lookup(idx, equal, ranges) for idx in indexes):
            advice = report_text("An existing index has matching leading keys. Check its predicate and definition before tuning.")
        else:
            include = []
            for target in statement.targetList or ():
                column = target.val
                if not isinstance(column, ast.ColumnRef) or not isinstance(column.fields[-1], ast.String):
                    include = []
                    break
                name = column.fields[-1].sval
                if name not in columns and name not in include:
                    include.append(name)
            suffix = " INCLUDE (" + ", ".join(map(quote_ident, include)) + ")" if 0 < len(include) <= 2 else ""
            advice = (report_text("Consider testing this index on a representative workload.")+"\n\n"
                      f"```sql\nCREATE INDEX ON public.{quote_ident(table)} ({', '.join(map(quote_ident, columns))}){suffix};\n```"
                      +"\n\n"+report_text("Additional indexes consume storage and add write overhead."))
    if verification:
        notes.append(report_text("Replaced the scalar count test with an existence check. Both statements returned "
                     "identical column names, types and complete rows in one read-only snapshot."))
        if verification.get("rule") == "distinct_exists":
            notes[-1] = report_text("Removed redundant DISTINCT inside EXISTS. Both scalar results and column metadata matched in one read-only snapshot.")
        if verification.get("rule") == "integer_predicate":
            notes[-1] = report_text("Removed integer addition by zero from the filter. Full results and column metadata matched in one read-only snapshot.")
        notes.append(report_text("Measured execution time for the verified rewrite: {} ms.",verification["time_ms"]))
    return (f"## Findings\n{' '.join(notes)}\n\n## Recommendations\n{advice}\n\n"
            +report_text("Index changes are advisory. Individual plan timings do not establish a repeatable speedup.")+"\n\n"
            f"## Final SQL\n```sql\n{sql}\n```")


def covers_lookup(index, equal, ranges):
    keys = index.get("key_columns", [index.get("leading_column")])
    return (set(keys[:len(equal)]) == set(equal)
            and keys[len(equal):len(equal) + len(ranges)] == ranges)
