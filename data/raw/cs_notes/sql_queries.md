---
doc_type: cs_notes
subject: sql
topic_tags: [sql, joins, group by, subqueries, window functions]
source_url: https://www.postgresql.org/docs/current/tutorial.html
contributor: 'PlacementPilot (original summary; further reading the PostgreSQL tutorial)'
---

# SQL: commands, joins, aggregation and classic interview queries

## Commands and clauses
- Q: DELETE vs TRUNCATE vs DROP? A: DELETE removes chosen rows (with WHERE), is logged row by row and can be rolled back. TRUNCATE removes all rows quickly, resets identity counters and usually cannot use WHERE. DROP removes the whole table including its structure.
- Q: WHERE vs HAVING? A: WHERE filters rows before grouping; HAVING filters groups after GROUP BY and can use aggregates, e.g. HAVING COUNT(*) > 5.
- Q: What is the logical order of execution of a SELECT? A: FROM/JOIN → WHERE → GROUP BY → HAVING → SELECT → DISTINCT → ORDER BY → LIMIT. This is why a column alias from SELECT cannot be used in WHERE.
- Q: UNION vs UNION ALL? A: UNION removes duplicates (slower, needs a sort or hash); UNION ALL keeps all rows.
- Q: CHAR vs VARCHAR? A: CHAR(n) is fixed length and padded with spaces; VARCHAR(n) stores only the characters used.
- Q: How do NULLs behave? A: NULL means unknown. Comparisons with = NULL are never true; use IS NULL. COUNT(column) ignores NULLs while COUNT(*) counts all rows. COALESCE(x, 0) replaces NULL.

## Joins
- Q: Explain the join types. A: INNER JOIN returns matching rows from both tables. LEFT JOIN returns all rows from the left table plus matches (NULLs where none). RIGHT JOIN is the mirror. FULL OUTER JOIN returns all rows from both. CROSS JOIN returns every combination. A self join joins a table to itself, e.g. employees to their managers.
- Q: Find employees who earn more than their manager. A: SELECT e.name FROM employee e JOIN employee m ON e.manager_id = m.id WHERE e.salary > m.salary;
- Q: Find customers who never placed an order. A: SELECT c.name FROM customers c LEFT JOIN orders o ON o.customer_id = c.id WHERE o.id IS NULL; (or use NOT EXISTS).

## Aggregation and subqueries
- Q: Count employees per department, only departments with more than 3. A: SELECT dept_id, COUNT(*) AS n FROM employee GROUP BY dept_id HAVING COUNT(*) > 3;
- Q: Second highest salary without LIMIT/TOP. A: SELECT MAX(salary) FROM employee WHERE salary < (SELECT MAX(salary) FROM employee);
- Q: Nth highest salary. A: SELECT DISTINCT salary FROM employee ORDER BY salary DESC LIMIT 1 OFFSET N-1; or use DENSE_RANK() and pick rank N.
- Q: Find duplicate emails. A: SELECT email FROM users GROUP BY email HAVING COUNT(*) > 1;
- Q: Delete duplicates keeping the lowest id. A: DELETE FROM users WHERE id NOT IN (SELECT MIN(id) FROM users GROUP BY email); (some databases need the subquery wrapped in a derived table).
- Q: Correlated vs non-correlated subquery? A: A non-correlated subquery runs once on its own. A correlated subquery refers to the outer row and conceptually runs once per outer row, e.g. employees earning above their department's average.
- Q: Employees earning above their department average. A: SELECT name FROM employee e WHERE salary > (SELECT AVG(salary) FROM employee WHERE dept_id = e.dept_id);
- Q: IN vs EXISTS? A: IN compares against a list of values; EXISTS checks whether the subquery returns any row and stops at the first match, which is often faster for large correlated subqueries. NOT IN behaves badly if the subquery returns a NULL.

## Window functions
- Q: What are window functions? A: Functions computed over a set of rows related to the current row without collapsing them, using OVER (PARTITION BY ... ORDER BY ...). Examples: ROW_NUMBER, RANK, DENSE_RANK, LAG, LEAD, running SUM.
- Q: RANK vs DENSE_RANK vs ROW_NUMBER? A: For salaries 100, 100, 90: ROW_NUMBER gives 1, 2, 3; RANK gives 1, 1, 3 (gaps); DENSE_RANK gives 1, 1, 2 (no gaps).
- Q: Top 2 earners in each department. A: SELECT * FROM (SELECT name, dept_id, salary, DENSE_RANK() OVER (PARTITION BY dept_id ORDER BY salary DESC) AS r FROM employee) t WHERE r <= 2;
- Q: Running total of sales by date. A: SELECT sale_date, SUM(amount) OVER (ORDER BY sale_date) AS running_total FROM sales;
- Q: Compare each day with the previous day. A: SELECT day, revenue, revenue - LAG(revenue) OVER (ORDER BY day) AS change FROM daily_revenue;

## Other
- Q: What is a CTE? A: A Common Table Expression, WITH name AS (SELECT ...), a named temporary result that makes complex queries readable. Recursive CTEs can walk hierarchies such as org charts.
- Q: What is SQL injection and how do you prevent it? A: An attack where user input is put directly into a query string and changes its meaning. Prevent it with parameterised queries / prepared statements, never by concatenating strings.
- Q: How do you speed up a slow query? A: Check the plan with EXPLAIN, add indexes on filtered and joined columns, select only needed columns, avoid functions on indexed columns in WHERE, and paginate large results.
