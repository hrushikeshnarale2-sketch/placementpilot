---
doc_type: cs_notes
subject: dbms
topic_tags: [dbms, er model, keys, normalization, relational algebra]
source_url: https://opentextbc.ca/dbdesign01/
contributor: 'PlacementPilot (original summary; further reading "Database Design" open textbook, CC BY)'
---

# DBMS: basics, keys, ER model and normalisation

## Basics
- Q: What is a DBMS and why use one over files? A: Software to store, query and manage data. It gives reduced redundancy, consistency through constraints, concurrent access, security, backup/recovery and a query language, which plain files do not.
- Q: DBMS vs RDBMS? A: An RDBMS stores data in related tables (relations) with keys and supports SQL and integrity constraints. MySQL, PostgreSQL and Oracle are RDBMSs.
- Q: What are the three levels of abstraction? A: Physical (how data is stored), logical/conceptual (what tables and relationships exist) and view (what a given user sees). This gives physical and logical data independence.
- Q: What is a schema vs an instance? A: A schema is the structure (tables, columns, types). An instance is the data stored at a given moment.
- Q: DDL vs DML vs DCL vs TCL? A: DDL defines structure (CREATE, ALTER, DROP, TRUNCATE). DML manipulates data (SELECT, INSERT, UPDATE, DELETE). DCL controls access (GRANT, REVOKE). TCL controls transactions (COMMIT, ROLLBACK, SAVEPOINT).

## Keys and constraints
- Q: Explain the types of keys. A: Super key: any set of columns that identifies a row uniquely. Candidate key: a minimal super key. Primary key: the chosen candidate key (unique, not null). Alternate key: other candidate keys. Composite key: a key with more than one column. Foreign key: a column that refers to a primary key in another table.
- Q: Primary key vs unique key? A: A table has one primary key, which cannot be null. It can have many unique keys, which allow a null in most databases.
- Q: What is referential integrity? A: Every foreign key value must match an existing primary key value (or be null). ON DELETE CASCADE / SET NULL define what happens when the parent row is deleted.
- Q: What is a surrogate key? A: An artificial key such as an auto-increment id, used when natural keys are long or can change.

## ER model
- Q: What is an ER diagram? A: A design diagram of entities (rectangles), attributes (ovals) and relationships (diamonds), with cardinalities such as 1:1, 1:N and M:N.
- Q: What is a weak entity? A: An entity that cannot be identified by its own attributes and depends on an owner entity, e.g. a dependent of an employee. It has a partial key and a double rectangle.
- Q: How is an M:N relationship stored? A: In a separate junction table whose primary key combines the foreign keys of both sides, e.g. enrolment(student_id, course_id).
- Q: Generalisation vs specialisation? A: Generalisation merges similar entities into a higher-level one (car, bike → vehicle); specialisation splits an entity into sub-types.

## Normalisation
- Q: What is normalisation and why? A: Organising tables to reduce redundancy and avoid update, insert and delete anomalies, by splitting tables based on functional dependencies.
- Q: What is a functional dependency? A: X → Y means the value of X determines the value of Y, e.g. roll_no → name.
- Q: Define 1NF. A: Every column holds atomic values and there are no repeating groups (no lists in a cell).
- Q: Define 2NF. A: In 1NF and no partial dependency: every non-key column depends on the whole primary key, not just part of a composite key.
- Q: Define 3NF. A: In 2NF and no transitive dependency: non-key columns depend only on the key, not on other non-key columns (e.g. remove dept_name when dept_id → dept_name).
- Q: Define BCNF. A: For every functional dependency X → Y, X is a super key. It is stricter than 3NF; 3NF allows Y to be a prime attribute.
- Q: What are 4NF and 5NF? A: 4NF removes multi-valued dependencies; 5NF removes join dependencies. They are rarely asked in depth for freshers.
- Q: What is denormalisation? A: Deliberately adding redundancy (e.g. storing a computed total) to make reads faster, at the cost of extra storage and update work. Common in reporting and analytics systems.
- Q: What are update, insert and delete anomalies? A: Update: changing one fact requires many row updates. Insert: cannot add a fact without unrelated data. Delete: deleting a row removes unrelated facts too.

## Relational algebra
- Q: Name the basic relational algebra operations. A: Selection σ (filter rows), projection π (pick columns), union, set difference, Cartesian product and rename; joins are derived from product plus selection.
