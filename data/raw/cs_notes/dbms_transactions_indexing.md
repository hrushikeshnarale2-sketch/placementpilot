---
doc_type: cs_notes
subject: dbms
topic_tags: [dbms, transactions, acid, concurrency control, indexing, nosql]
source_url: https://opentextbc.ca/dbdesign01/
contributor: 'PlacementPilot (original summary; further reading "Database Design" open textbook, CC BY, and the PostgreSQL documentation)'
---

# DBMS: transactions, concurrency, indexing and NoSQL

## Transactions and ACID
- Q: What is a transaction? A: A sequence of operations treated as one logical unit, e.g. debit one account and credit another. Either all of it happens or none of it does.
- Q: Explain ACID. A: Atomicity: all or nothing (undo log). Consistency: moves the database from one valid state to another, respecting constraints. Isolation: concurrent transactions do not see each other's partial work. Durability: once committed, changes survive crashes (redo log / write-ahead log).
- Q: What are the transaction states? A: Active, partially committed, committed, failed and aborted.
- Q: What is a schedule and serializability? A: A schedule is an interleaving of operations from several transactions. It is serializable if its result equals some serial (one after another) order. Conflict serializability is tested with a precedence graph: no cycle means serializable.

## Concurrency problems and isolation levels
- Q: Name the concurrency anomalies. A: Dirty read (reading uncommitted data), non-repeatable read (same row read twice gives different values), phantom read (a re-run query returns new rows) and lost update.
- Q: What are the SQL isolation levels? A: Read Uncommitted (allows dirty reads), Read Committed (no dirty reads), Repeatable Read (no non-repeatable reads), Serializable (no phantoms). Higher isolation means less concurrency.
- Q: What is two-phase locking (2PL)? A: A transaction acquires locks in a growing phase and releases them in a shrinking phase, never acquiring after releasing. It guarantees conflict serializability; strict 2PL holds write locks until commit to avoid cascading aborts.
- Q: Shared vs exclusive locks? A: Shared (read) locks can be held by many transactions at once; an exclusive (write) lock is held by one and blocks all others.
- Q: What is MVCC? A: Multi-version concurrency control (used by PostgreSQL and MySQL InnoDB). Writers create new row versions, so readers see a consistent snapshot without blocking writers.
- Q: What is optimistic vs pessimistic concurrency? A: Pessimistic locks data before using it. Optimistic proceeds without locks and checks for conflicts at commit (e.g. with a version number), retrying if needed.

## Indexing
- Q: What is an index? A: A separate data structure (usually a B+ tree) that lets the database find rows by column value without scanning the whole table. It speeds up reads but costs storage and slows inserts and updates.
- Q: Clustered vs non-clustered index? A: A clustered index decides the physical order of rows (one per table, often the primary key). A non-clustered index is a separate structure with pointers to rows; a table can have many.
- Q: Why B+ trees for indexes? A: They are balanced and shallow (high fan-out), so lookups take few disk reads, and leaf nodes are linked, which makes range queries efficient.
- Q: When is a hash index better? A: For exact equality lookups. It cannot do range queries or ordering.
- Q: What is a composite index and the leftmost-prefix rule? A: An index on (a, b, c) helps queries filtering on a, on a and b, or on a, b and c, but not on b alone.
- Q: When should you not add an index? A: On small tables, low-selectivity columns (like a boolean) or write-heavy tables where index maintenance costs more than it saves.

## Recovery and other topics
- Q: How does a database recover after a crash? A: Using the write-ahead log: redo committed changes that had not reached disk and undo uncommitted ones. Checkpoints limit how much log must be replayed.
- Q: What is a view? A: A stored query that acts like a virtual table. It simplifies complex queries and restricts which columns users can see. A materialised view stores the result physically and must be refreshed.
- Q: What is a trigger and a stored procedure? A: A trigger runs automatically on INSERT, UPDATE or DELETE. A stored procedure is named SQL code you call explicitly, which can take parameters.
- Q: What is sharding vs replication? A: Sharding splits data across servers by a key to scale writes and storage. Replication copies the same data to several servers for read scaling and availability.

## SQL vs NoSQL
- Q: SQL vs NoSQL databases? A: SQL databases have fixed schemas, joins and strong ACID guarantees. NoSQL databases (document, key-value, column-family, graph) have flexible schemas and scale horizontally, often trading strict consistency for availability.
- Q: Give NoSQL examples and uses. A: MongoDB (documents, product catalogues), Redis (key-value cache, sessions), Cassandra (wide-column, high write volume), Neo4j (graph, social networks).
- Q: What is the CAP theorem? A: During a network partition a distributed system must choose between consistency (every read sees the latest write) and availability (every request gets a response). Partition tolerance is required in practice.
