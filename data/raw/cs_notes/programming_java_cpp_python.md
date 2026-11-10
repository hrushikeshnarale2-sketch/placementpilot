---
doc_type: cs_notes
subject: programming
topic_tags: [programming basics, java, cpp, python, oops]
source_url: https://docs.oracle.com/javase/tutorial/
contributor: 'PlacementPilot (original summary; further reading the Java Tutorials, cppreference.com and the Python tutorial)'
---

# Programming languages: Java, C/C++ and Python interview basics

## Java
- Q: JDK vs JRE vs JVM? A: The JVM runs bytecode. The JRE is the JVM plus core libraries needed to run programs. The JDK is the JRE plus development tools (javac, debugger).
- Q: Why is Java platform independent? A: javac compiles source to bytecode, which any platform's JVM can run ("write once, run anywhere"). The JVM itself is platform specific.
- Q: == vs equals()? A: == compares references for objects (and values for primitives). equals() compares logical content when overridden, as String does. Override hashCode() whenever you override equals().
- Q: Why are Strings immutable in Java? A: For security (class loading, file paths), thread safety, caching in the string pool and stable hash codes. Use StringBuilder for repeated modification (StringBuffer is the synchronised version).
- Q: final vs finally vs finalize? A: final makes a variable constant, a method non-overridable or a class non-extendable. finally is a block that always runs after try/catch. finalize() was a deprecated hook before garbage collection.
- Q: Checked vs unchecked exceptions? A: Checked exceptions (IOException) must be caught or declared with throws. Unchecked exceptions (NullPointerException, ArithmeticException) extend RuntimeException and are not checked at compile time.
- Q: ArrayList vs LinkedList? A: ArrayList is a dynamic array: O(1) random access, O(n) inserts in the middle. LinkedList is doubly linked: O(1) insert/remove at known nodes, O(n) access by index.
- Q: HashMap vs Hashtable vs ConcurrentHashMap? A: HashMap is unsynchronised and allows one null key. Hashtable is synchronised (legacy) and allows no nulls. ConcurrentHashMap is thread-safe with fine-grained locking and is preferred for concurrency.
- Q: How does HashMap work internally? A: An array of buckets; the key's hashCode picks a bucket and equals() finds the entry. Collisions are chained in a list that becomes a balanced tree above 8 entries (Java 8+). It resizes when size exceeds capacity × load factor (0.75).
- Q: What is garbage collection? A: The JVM automatically frees objects that are no longer reachable. Heap generations (young, old) make collection efficient because most objects die young.
- Q: What is the static keyword? A: A static member belongs to the class, not to an instance; it is shared by all objects and can be used without creating one.

## C and C++
- Q: C vs C++? A: C is procedural. C++ adds classes, inheritance, polymorphism, templates, references, exceptions, namespaces and the STL.
- Q: Pointer vs reference in C++? A: A pointer holds an address, can be null, can be reassigned and needs dereferencing. A reference is an alias that must be initialised, cannot be null and cannot be reseated.
- Q: malloc/free vs new/delete? A: malloc allocates raw memory and does not call constructors; new allocates and calls the constructor and is type safe. Never mix them.
- Q: Stack vs heap memory? A: The stack holds local variables and function frames, is automatic and fast but limited. The heap holds dynamically allocated memory that lives until freed (or garbage collected), and is larger but slower.
- Q: What is a memory leak and a dangling pointer? A: A leak is allocated memory that is never freed. A dangling pointer points to memory that has already been freed. Smart pointers (unique_ptr, shared_ptr) and RAII prevent both.
- Q: What is a struct vs class in C++? A: They are identical except members are public by default in a struct and private by default in a class.
- Q: What are templates? A: Compile-time generics that let one function or class work with many types, e.g. vector<int> and vector<string>.
- Q: Call by value vs call by reference? A: Call by value copies the argument, so changes do not affect the caller. Call by reference passes an alias (or pointer), so changes are visible to the caller. Java is always pass by value (object references are copied).

## Python
- Q: List vs tuple? A: Lists are mutable and use slightly more memory; tuples are immutable, hashable (if their items are) and can be dictionary keys.
- Q: is vs ==? A: == compares values; is checks whether two names refer to the same object.
- Q: What are *args and **kwargs? A: *args collects extra positional arguments into a tuple; **kwargs collects extra keyword arguments into a dict.
- Q: What is a decorator? A: A function that takes a function and returns a new function that adds behaviour (logging, timing, caching) without changing the original's code, applied with @decorator.
- Q: What is a generator? A: A function that uses yield to produce values lazily one at a time, saving memory for large sequences.
- Q: Shallow vs deep copy? A: A shallow copy creates a new container but shares nested objects; a deep copy (copy.deepcopy) recursively copies everything.
- Q: What is the GIL? A: CPython's Global Interpreter Lock allows only one thread to run Python bytecode at a time, so threads help with I/O-bound work; use multiprocessing for CPU-bound work.
- Q: How is memory managed in Python? A: Reference counting frees objects when their count reaches zero, plus a cyclic garbage collector for reference cycles.
