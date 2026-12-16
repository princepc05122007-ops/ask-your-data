import pytest
from sqlglot.errors import ParseError

from ask_your_data.safety import UnsafeSQLError, validate_readonly


@pytest.mark.parametrize("sql", [
    "SELECT * FROM orders",
    "select city, count(*) from customers group by city order by 2 desc limit 5;",
    "WITH t AS (SELECT customer_id, SUM(quantity*unit_price) s FROM order_items GROUP BY 1) SELECT * FROM t",
    "SELECT a FROM x UNION SELECT b FROM y",
    "SELECT 'DROP TABLE users' AS note",  # keyword inside a string literal is harmless
])
def test_allows_read_only(sql):
    assert validate_readonly(sql)


@pytest.mark.parametrize("sql", [
    "DROP TABLE orders",
    "DELETE FROM orders WHERE 1=1",
    "UPDATE customers SET city='X'",
    "INSERT INTO customers VALUES (1,'a','b','c','d','2020-01-01')",
    "SELECT 1; DROP TABLE orders",
    "ALTER TABLE orders ADD COLUMN x INT",
    "PRAGMA writable_schema=1",
    "ATTACH DATABASE 'evil.db' AS e",
    "CREATE TABLE t AS SELECT * FROM orders",
    "/* sneaky */ DELETE FROM orders",
    "",
])
def test_blocks_writes(sql):
    with pytest.raises(UnsafeSQLError):
        validate_readonly(sql)


def test_syntax_error_is_not_a_safety_error():
    with pytest.raises(ParseError):
        validate_readonly("SELECT FROM WHERE")
