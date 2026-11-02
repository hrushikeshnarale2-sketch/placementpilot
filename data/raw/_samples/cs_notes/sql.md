---
doc_type: cs_notes
subject: sql
topic_tags: [sql, dbms, joins, aggregation]
source_url: synthetic
---

# SQL notes (SYNTHETIC SAMPLE)

## Core clauses
SELECT, FROM, WHERE (filters rows), GROUP BY, HAVING (filters groups), ORDER BY, LIMIT.

## Joins
INNER returns matches in both tables; LEFT keeps all left rows; a self join compares rows in one table.

## Common patterns
Second-highest salary: `SELECT MAX(salary) FROM emp WHERE salary < (SELECT MAX(salary) FROM emp);`
Employees earning more than their manager: self join `emp e JOIN emp m ON e.manager_id = m.id`.
Window functions: `RANK() OVER (PARTITION BY dept ORDER BY salary DESC)`.

## Common interview questions
- Q: WHERE vs HAVING? A: WHERE filters before grouping, HAVING filters aggregated groups.
- Q: UNION vs UNION ALL? A: UNION removes duplicates; UNION ALL keeps them and is faster.
- Q: What is a view? A: A stored query that behaves like a virtual table.
