from __future__ import annotations

import ast
import math
from datetime import date, datetime
from typing import Any

import pandas as pd


DATAFRAME_METHODS = {
    "agg", "assign", "drop_duplicates", "groupby", "head", "merge", "rename",
    "reset_index", "round", "sort_values", "sum", "to_dict", "value_counts",
}
SERIES_METHODS = {
    "astype", "between", "eq", "ge", "gt", "isin", "le", "lt", "ne", "sum", "tolist",
}
ACCESSORS = {"dt", "str", "loc", "iloc"}
ACCESSOR_METHODS = {"contains", "endswith", "month", "quarter", "startswith", "year"}
SAFE_PANDAS_FUNCTIONS = {"to_datetime", "to_numeric"}
ALLOWED_NODES = (
    ast.Expression, ast.Name, ast.Load, ast.Constant, ast.Dict, ast.List, ast.Tuple,
    ast.Subscript, ast.Slice, ast.Call, ast.Attribute, ast.Compare, ast.BoolOp,
    ast.BinOp, ast.UnaryOp, ast.And, ast.Or, ast.Not, ast.Eq, ast.NotEq,
    ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.In, ast.NotIn, ast.Add, ast.Sub,
    ast.Mult, ast.Div, ast.BitAnd, ast.BitOr, ast.USub, ast.UAdd, ast.keyword,
)


class UnsafeExpression(ValueError):
    pass


def _validate(tree: ast.AST, frame_names: set[str]) -> None:
    for node in ast.walk(tree):
        if not isinstance(node, ALLOWED_NODES):
            raise UnsafeExpression(f"Nicht erlaubter Python-Ausdruck: {type(node).__name__}")
        if isinstance(node, ast.Name) and node.id not in frame_names | {"pd"}:
            raise UnsafeExpression(f"Nicht erlaubter Name: {node.id}")
        if isinstance(node, ast.Attribute):
            if node.attr.startswith("_"):
                raise UnsafeExpression("Private Attribute sind nicht erlaubt.")
            if node.attr not in DATAFRAME_METHODS | SERIES_METHODS | ACCESSORS | ACCESSOR_METHODS | SAFE_PANDAS_FUNCTIONS:
                raise UnsafeExpression(f"Nicht erlaubter pandas-Zugriff: {node.attr}")
        if isinstance(node, ast.Call):
            function = node.func
            if isinstance(function, ast.Name):
                raise UnsafeExpression("Aufruf nur freigegebener pandas-Methoden zulässig.")
            if isinstance(function, ast.Attribute):
                allowed = DATAFRAME_METHODS | SERIES_METHODS | ACCESSOR_METHODS | SAFE_PANDAS_FUNCTIONS
                if function.attr not in allowed:
                    raise UnsafeExpression(f"Nicht erlaubter Methodenaufruf: {function.attr}")


def _native(value: Any) -> Any:
    if isinstance(value, pd.DataFrame):
        return _native(value.head(100).to_dict(orient="records"))
    if isinstance(value, pd.Series):
        return _native(value.head(100).to_dict())
    if isinstance(value, dict):
        return {str(key): _native(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_native(item) for item in value[:100]]
    if hasattr(value, "item"):
        return _native(value.item())
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, (date, datetime, pd.Timestamp)):
        return value.isoformat()
    if isinstance(value, (str, int, float, bool, type(None))):
        return value
    raise ValueError(f"Nicht unterstützter Ergebnis-Typ: {type(value).__name__}")


def execute_expression(expression: str, frames: dict[str, pd.DataFrame]) -> Any:
    tree = ast.parse(expression, mode="eval")
    _validate(tree, set(frames))
    value = eval(compile(tree, "<agent-pandas-expression>", "eval"), {"__builtins__": {}}, {**frames, "pd": pd})
    return _native(value)