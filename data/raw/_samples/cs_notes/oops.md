---
doc_type: cs_notes
subject: oops
topic_tags: [oops, inheritance, polymorphism, encapsulation, abstraction]
source_url: synthetic
---

# OOPS notes (SYNTHETIC SAMPLE)

## Four pillars
Encapsulation bundles data with methods and hides internals. Abstraction exposes only what is needed.
Inheritance lets a class reuse another class's behaviour. Polymorphism lets one interface have many forms.

## Polymorphism
Compile-time: method overloading (same name, different parameters). Run-time: method overriding (subclass
redefines a parent method, resolved via virtual dispatch).

## Abstract class vs interface
An abstract class can hold state and partial implementation; a class extends only one. An interface
defines a contract; a class can implement many.

## SOLID (short)
Single responsibility, open/closed, Liskov substitution, interface segregation, dependency inversion.

## Common interview questions
- Q: What is a constructor? A: A special method that initialises a new object.
- Q: Can we override a static method? A: No, static methods are hidden, not overridden.
- Q: What is the diamond problem? A: Ambiguity when a class inherits the same method from two parents.
