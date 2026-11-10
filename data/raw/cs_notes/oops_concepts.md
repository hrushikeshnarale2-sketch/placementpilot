---
doc_type: cs_notes
subject: oops
topic_tags: [oops, encapsulation, inheritance, polymorphism, abstraction, solid]
source_url: https://docs.oracle.com/javase/tutorial/java/concepts/
contributor: 'PlacementPilot (original summary; further reading the Java Tutorials "Object-Oriented Programming Concepts")'
---

# OOP: core concepts, design principles and patterns

## Core concepts
- Q: What are the four pillars of OOP? A: Encapsulation (bundle data with methods and hide internal state), Abstraction (expose only what is needed, hide how), Inheritance (a class reuses and extends another) and Polymorphism (one interface, many implementations).
- Q: Class vs object? A: A class is a blueprint defining fields and methods. An object is an instance of a class with its own state in memory.
- Q: Encapsulation vs abstraction? A: Encapsulation is about hiding data (private fields with getters and setters) to protect invariants. Abstraction is about hiding complexity behind a simple interface, e.g. a car's steering wheel.
- Q: What are access modifiers? A: In Java: private (class only), default/package-private (same package), protected (package plus subclasses) and public (everywhere). C++ has private, protected and public.
- Q: What is a constructor? A: A special method called when an object is created to initialise it. It has the class's name and no return type. Types: default, parameterised and copy constructors (C++).
- Q: What is a destructor? A: In C++, a method (~ClassName) called when an object is destroyed to release resources. Java has no destructors; garbage collection reclaims memory, and try-with-resources closes resources.

## Inheritance
- Q: Name the types of inheritance. A: Single, multilevel, hierarchical, multiple and hybrid. Java supports multiple inheritance only through interfaces.
- Q: Why doesn't Java support multiple inheritance of classes? A: To avoid the diamond problem, where a class inherits the same method from two parents and the call is ambiguous. Interfaces with default methods must resolve such conflicts explicitly.
- Q: How does C++ solve the diamond problem? A: With virtual inheritance, so only one copy of the common base class exists.
- Q: IS-A vs HAS-A? A: IS-A is inheritance (a Dog is an Animal). HAS-A is composition (a Car has an Engine). Prefer composition when the relationship is not truly "is a", because it is more flexible.
- Q: Aggregation vs composition? A: Both are HAS-A. In composition the part cannot exist without the whole (a room in a house). In aggregation the part can exist independently (a player in a team).

## Polymorphism
- Q: Compile-time vs runtime polymorphism? A: Compile-time (static) is method overloading (and operator overloading in C++), resolved by the compiler from parameter types. Runtime (dynamic) is method overriding, resolved by the object's actual type through dynamic dispatch.
- Q: Overloading vs overriding? A: Overloading: same name, different parameter lists, in the same class. Overriding: a subclass provides its own version of a parent method with the same signature.
- Q: What is a virtual function? A: In C++, a function declared virtual so calls through a base pointer or reference run the derived class's version. It works through a vtable. A pure virtual function (= 0) makes the class abstract.
- Q: Can you override a static or private method? A: No. Static methods are hidden, not overridden, and private methods are not visible to subclasses.

## Abstraction
- Q: Abstract class vs interface? A: An abstract class can have state, constructors and implemented methods, and a class extends only one. An interface defines a contract (methods, plus default and static methods in Java 8+), has no instance state, and a class can implement many. Use an abstract class for shared base behaviour and interfaces for capabilities.
- Q: Can an abstract class have a constructor? A: Yes. It runs when a subclass object is created, to initialise the shared fields.

## Design principles
- Q: Explain SOLID. A: Single Responsibility (a class has one reason to change), Open/Closed (open for extension, closed for modification), Liskov Substitution (a subclass must be usable wherever its parent is), Interface Segregation (many small interfaces over one fat one), Dependency Inversion (depend on abstractions, not concrete classes).
- Q: What are coupling and cohesion? A: Coupling is how dependent classes are on each other; aim low. Cohesion is how focused a class's responsibilities are; aim high.
- Q: What is the Singleton pattern? A: Ensures a class has one instance with a global access point, e.g. a configuration or connection pool. Private constructor plus a static getInstance(); in multithreaded code use double-checked locking or an enum.
- Q: Explain the Factory, Observer and Strategy patterns. A: Factory creates objects without exposing the exact class to the caller. Observer lets objects subscribe to events from a subject (UI listeners, notifications). Strategy swaps algorithms behind an interface at runtime (e.g. payment methods).
- Q: Design a parking lot (common LLD question). How do you start? A: Clarify requirements (vehicle types, levels, payment), identify classes (ParkingLot, Level, Spot, Vehicle subclasses, Ticket, Payment), define relationships and responsibilities, then key methods (park, unpark, findSpot) and how to handle concurrency.
