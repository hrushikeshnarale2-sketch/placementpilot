---
doc_type: cs_notes
subject: dbms
topic_tags: [dbms, normalization, transactions, indexing, sql]
source_url: synthetic
---

# DBMS notes (SYNTHETIC SAMPLE)

## Normalization
1NF: atomic values. 2NF: 1NF and no partial dependency on part of a composite key. 3NF: 2NF and no
transitive dependency. BCNF: every determinant is a candidate key.

## Transactions and ACID
Atomicity (all or nothing), Consistency (constraints hold), Isolation (concurrent transactions do not
interfere), Durability (committed data survives crashes). Isolation levels: read uncommitted, read
committed, repeatable read, serializable.

## Indexing
An index is a separate structure (usually a B+ tree) that maps key values to rows so lookups take
O(log n) instead of a full scan. Clustered index decides the physical order; a table has at most one.

## Keys and joins
Primary, candidate, foreign and composite keys. Inner, left, right, full outer and self joins.

## Common interview questions
- Q: What is 2NF? A: A relation in 1NF where every non-key attribute depends on the whole primary key.
- Q: DELETE vs TRUNCATE vs DROP? A: Row-wise and logged; remove all rows fast; remove the table itself.
- Q: Why not index every column? A: Indexes cost storage and slow down writes.
