"""Generate CLEARLY SYNTHETIC sample knowledge-base files in data/raw/_samples/.

These exist only so the RAG pipeline can be built and tested before real,
curated interview data is collected. Every file has `source_url: synthetic`
and `contributor: synthetic-generator`. Do not present them as real experiences.

Run: python scripts/make_samples.py   (overwrites data/raw/_samples/)
"""

import random
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "_samples"

# ---------------------------------------------------------------------------
# Question pools (summaries of well-known problem types, in our own words)
# ---------------------------------------------------------------------------
QUESTIONS: dict[str, list[str]] = {
    "arrays": ["Find the contiguous subarray with the largest sum (Kadane's algorithm)",
               "Rotate an array to the right by k positions in place",
               "Find the missing number in an array containing 1..n",
               "Merge all overlapping intervals",
               "Return an array where each element is the product of all others, without division"],
    "strings": ["Check whether two strings are anagrams",
                "Find the longest palindromic substring",
                "Reverse the order of words in a sentence",
                "Print the frequency of each character in a string"],
    "hashing": ["Two Sum: find indices of two numbers adding up to a target",
                "Length of the longest consecutive-number sequence in an unsorted array",
                "Group a list of words into anagram groups",
                "Find the first non-repeating character in a string"],
    "sliding window": ["Longest substring without repeating characters",
                       "Maximum sum of any subarray of size k",
                       "Smallest window of a string containing all characters of another"],
    "two pointers": ["Container with most water", "Find all unique triplets that sum to zero (3Sum)",
                     "Remove duplicates from a sorted array in place"],
    "stack/queue": ["Check if a bracket sequence is balanced", "Next greater element for every array item",
                    "Implement a queue using two stacks", "Design a stack that returns the minimum in O(1)"],
    "linked list": ["Reverse a singly linked list (iterative and recursive)",
                    "Detect a cycle in a linked list and find its start",
                    "Merge two sorted linked lists", "Find the middle node of a linked list",
                    "Design an LRU cache"],
    "trees": ["Level-order traversal of a binary tree", "Lowest common ancestor of two nodes",
              "Diameter of a binary tree", "Maximum path sum in a binary tree",
              "Zigzag level-order traversal", "Serialize and deserialize a binary tree"],
    "bst": ["Check whether a binary tree is a valid BST", "Find the k-th smallest element in a BST"],
    "heaps": ["Find the k-th largest element in an array", "Merge k sorted lists",
              "Top k most frequent elements", "Running median of a data stream"],
    "graphs": ["Count the number of islands in a grid",
               "Can all courses be finished given prerequisites? (cycle detection / topological sort)",
               "Minimum minutes until all oranges rot (multi-source BFS)", "Clone an undirected graph"],
    "shortest path": ["Network delay time with Dijkstra's algorithm",
                      "Cheapest flight with at most k stops"],
    "union find": ["Number of connected provinces", "Find the redundant edge that creates a cycle"],
    "greedy": ["Maximum number of non-overlapping meetings", "Jump game: can you reach the last index?",
               "Minimum number of railway platforms needed"],
    "binary search": ["Search in a rotated sorted array", "First and last position of a target in a sorted array",
                      "Allocate minimum number of pages (binary search on answer)"],
    "recursion/backtracking": ["Generate all permutations of a string", "Place N queens on an N x N board",
                               "Generate all subsets of a set", "Word search in a grid"],
    "dynamic programming": ["Longest increasing subsequence", "0/1 knapsack", "Minimum coins to make an amount",
                            "Edit distance between two strings", "Longest common subsequence",
                            "Maximum money robbing non-adjacent houses"],
    "bit manipulation": ["Find the element that appears once when all others appear twice (XOR)",
                         "Count set bits for every number from 0 to n"],
    "math": ["Print all primes up to n (Sieve of Eratosthenes)", "Find GCD and LCM of two numbers",
             "Print a number pyramid pattern"],
    "puzzles": ["25 horses, 5 tracks: minimum races to find the fastest 3",
                "Two eggs and 100 floors: minimise the worst-case number of drops",
                "Expected number of coin tosses to get two heads in a row"],
    "sql": ["Write a query for the second-highest salary", "Find employees earning more than their managers",
            "Difference between WHERE and HAVING, with an example"],
    "oops": ["Explain the four pillars of OOP with real examples", "Method overloading vs overriding",
             "Abstract class vs interface: when would you use each?", "What is a virtual function?"],
    "os": ["Process vs thread", "Four necessary conditions for deadlock and how to avoid it",
           "How paging and virtual memory work", "Mutex vs semaphore"],
    "dbms": ["Explain normalization up to BCNF with an example", "What are ACID properties?",
             "How does an index (B+ tree) speed up queries?", "Types of joins with examples"],
    "cn": ["OSI vs TCP/IP model", "What happens when you type a URL in the browser?", "TCP vs UDP"],
    "behavioural": ["Tell me about yourself", "Why do you want to join us?",
                    "Describe a time you disagreed with a teammate", "What is your biggest failure?",
                    "Where do you see yourself in five years?", "Are you open to relocation and shifts?"],
    "projects": ["Walk me through your final-year project and your exact role",
                 "Why did you choose this tech stack for your project?",
                 "What was the hardest bug you fixed in your project?"],
    "aptitude": ["Quantitative: time and work, percentages, profit and loss",
                 "Logical reasoning: seating arrangement and blood relations",
                 "Verbal: reading comprehension and sentence correction"],
    "sorting": ["Sort an array of 0s, 1s and 2s in one pass", "Sort characters of a string by frequency"],
    "system design": ["High-level design of a URL shortener", "Design the classes for a parking lot"],
}

DSA = ["arrays", "strings", "hashing", "sliding window", "two pointers", "stack/queue", "linked list",
       "trees", "bst", "heaps", "graphs", "shortest path", "union find", "greedy", "binary search",
       "recursion/backtracking", "dynamic programming", "bit manipulation"]
EASY_DSA = ["arrays", "strings", "hashing", "math", "stack/queue", "linked list"]
CORE = ["oops", "os", "dbms", "cn", "sql"]

# Round = (key, title, description, topic pool, number of questions)
COMPANIES: dict[str, dict] = {
    "TCS": {"role": "Ninja / Digital", "loc": "Mumbai", "rounds": [
        ("aptitude", "TCS NQT (Online Test)", "Numerical, verbal and reasoning sections plus 2 coding questions.",
         ["aptitude"] + EASY_DSA, 3),
        ("technical", "Technical Interview", "Mostly project and core CS questions; one simple coding question.",
         ["projects", "oops", "dbms", "sql"] + EASY_DSA, 4),
        ("managerial", "Managerial Round", "Situational questions and project discussion.", ["projects", "behavioural"], 2),
        ("hr", "HR Interview", "Documents, relocation and shift flexibility.", ["behavioural"], 2)]},
    "Infosys": {"role": "Systems Engineer / Specialist Programmer", "loc": "Mysuru", "rounds": [
        ("oa", "Online Assessment", "3 coding questions of increasing difficulty in 3 hours.",
         ["arrays", "greedy", "dynamic programming", "graphs", "strings"], 3),
        ("technical", "Technical + HR Interview", "Resume-based; OOPs, DBMS and one coding question.",
         ["projects", "oops", "dbms", "sql", "arrays", "strings"], 4),
        ("hr", "HR Discussion", "Short HR questions at the end.", ["behavioural"], 2)]},
    "Wipro": {"role": "Project Engineer", "loc": "Bengaluru", "rounds": [
        ("aptitude", "NLTH Online Test", "Aptitude, written English essay and 2 coding questions.",
         ["aptitude"] + EASY_DSA, 3),
        ("technical", "Technical Interview", "Basics of C/Java, OOPs, DBMS and the final-year project.",
         ["projects", "oops", "dbms", "os"] + EASY_DSA, 4),
        ("hr", "HR Interview", "Bond, relocation and general questions.", ["behavioural"], 2)]},
    "Accenture": {"role": "Associate Software Engineer", "loc": "Hyderabad", "rounds": [
        ("aptitude", "Cognitive and Technical Assessment", "Verbal, reasoning, pseudo-code and MS Office/cloud MCQs.",
         ["aptitude", "oops", "cn"], 3),
        ("oa", "Coding Assessment", "2 coding questions in 45 minutes.", EASY_DSA + ["sorting"], 2),
        ("communication", "Communication Assessment", "Automated spoken-English test: reading, listening, repeating.",
         ["behavioural"], 1),
        ("technical", "Technical + HR Interview", "Project, cloud basics and behavioural questions.",
         ["projects", "oops", "dbms", "behavioural"], 4)]},
    "Amazon": {"role": "SDE-1", "loc": "Hyderabad", "rounds": [
        ("oa", "Online Assessment", "2 coding questions in 90 minutes plus a work-style survey.",
         ["arrays", "hashing", "sliding window", "heaps", "graphs", "dynamic programming", "greedy"], 2),
        ("technical", "Technical Interview 1", "DSA with focus on clean code and complexity; one leadership-principle question.",
         ["trees", "linked list", "hashing", "heaps", "binary search"], 3),
        ("technical", "Technical Interview 2", "Harder DSA and follow-ups on edge cases.",
         ["graphs", "dynamic programming", "trees", "stack/queue"], 3),
        ("hr", "Bar Raiser", "Leadership principles in STAR format plus one coding question.",
         ["behavioural", "projects", "arrays"], 3)]},
    "Microsoft": {"role": "Software Engineer (New Grad)", "loc": "Hyderabad", "rounds": [
        ("oa", "Online Coding Test", "2-3 coding questions on a timed platform.",
         ["arrays", "strings", "dynamic programming", "graphs", "greedy"], 3),
        ("technical", "Technical Interview 1", "DSA and OOP concepts.", ["trees", "linked list", "oops", "hashing"], 3),
        ("technical", "Technical Interview 2", "Problem solving plus a small design question.",
         ["graphs", "dynamic programming", "system design", "binary search"], 3),
        ("hr", "AA / Hiring Manager Round", "Projects, teamwork and a coding question.",
         ["projects", "behavioural", "os"], 3)]},
    "Zoho": {"role": "Member Technical Staff", "loc": "Chennai", "rounds": [
        ("aptitude", "Written Test", "Aptitude plus C output-prediction questions.", ["aptitude", "math"], 3),
        ("coding", "Basic Programming Round", "5 small programs on a machine (patterns, strings, arrays).",
         ["math", "strings", "arrays"], 4),
        ("coding", "Advanced Programming Round", "Build a small console application (e.g. a booking system) with OOP.",
         ["oops", "system design", "hashing"], 2),
        ("technical", "Technical HR", "Discussion of the code you wrote and your projects.", ["projects", "oops", "dbms"], 3),
        ("hr", "General HR", "Family background, relocation to Chennai, career goals.", ["behavioural"], 2)]},
    "Goldman Sachs": {"role": "Analyst (Engineering)", "loc": "Bengaluru", "rounds": [
        ("oa", "Online Assessment", "Coding, quantitative aptitude and CS fundamentals MCQs.",
         ["arrays", "dynamic programming", "math", "aptitude"], 3),
        ("technical", "Technical Interview 1", "DSA and probability puzzles.",
         ["dynamic programming", "trees", "puzzles", "hashing"], 3),
        ("technical", "Technical Interview 2", "DSA, OS and DBMS; resume deep-dive.",
         ["graphs", "heaps", "os", "dbms", "sql"], 3),
        ("hr", "HR / Fit Round", "Why finance, teamwork and pressure situations.", ["behavioural", "projects"], 2)]},
}


def _front_matter(fields: dict) -> str:
    lines = ["---"]
    for k, v in fields.items():
        lines.append(f"{k}: [{', '.join(v)}]" if isinstance(v, list) else f"{k}: {v}")
    lines.append("---")
    return "\n".join(lines)


def make_experience(company: str, spec: dict, n: int) -> tuple[str, str]:
    """Build one synthetic experience file. Returns (filename, text)."""
    rng = random.Random(f"{company}-{n}")
    year = 2023 + n  # 2024, 2025, 2026
    offer = ["selected", "rejected", "selected"][n - 1]
    body, all_tags = [], []
    for i, (_key, title, desc, pool, k) in enumerate(spec["rounds"], start=1):
        lines = [f"## Round {i} — {title}", desc]
        for topic in rng.sample(pool, min(k, len(pool))):
            q = rng.choice(QUESTIONS[topic])
            lines.append(f"- {q} (topic: {topic})")
            all_tags.append(topic)
        body.append("\n".join(lines))
    tips = rng.choice([
        "Revise core CS subjects; interviewers went back to basics whenever an answer was vague.",
        "Think aloud while coding and state the complexity before you are asked.",
        "Know every line of your resume; most follow-ups came from the projects section.",
        "Practise timed tests: the online round was the main filter.",
    ])
    body.append(f"## Overall tips\n{tips}")
    tags = sorted(set(all_tags))
    fm = _front_matter({
        "doc_type": "experience", "company": company, "role": spec["role"], "year": year,
        "location": spec["loc"], "offer": offer, "rounds": [r[0] for r in spec["rounds"]],
        "topic_tags": tags, "source_url": "synthetic", "contributor": "synthetic-generator",
    })
    head = (f"# {company} {spec['role']} — {year} — Campus (SYNTHETIC SAMPLE)\n\n"
            "> Synthetic sample for development. Not a real interview experience.")
    slug = company.lower().replace(" ", "_")
    return f"{slug}_{n}.md", f"{fm}\n\n{head}\n\n" + "\n\n".join(body) + "\n"


JD_SKILLS: dict[str, tuple[list[str], list[str], str]] = {
    "TCS": (["Java or Python", "SQL", "OOPs", "basic data structures", "communication skills"],
            ["cloud basics", "Git", "web development"], "B.E./B.Tech, 60% throughout, no active backlogs"),
    "Infosys": (["Java or Python", "data structures and algorithms", "SQL", "OOPs"],
                ["Spring Boot", "REST APIs", "Git"], "B.E./B.Tech 2026 batch, 60% or 6.0 CGPA"),
    "Wipro": (["C, C++ or Java", "DBMS", "OOPs", "problem solving"], ["Linux", "Git", "testing basics"],
              "60% in 10th, 12th and graduation"),
    "Accenture": (["programming fundamentals", "SQL", "cloud fundamentals", "communication skills"],
                  ["AWS or Azure", "agile", "JavaScript"], "B.E./B.Tech, no more than one active backlog"),
    "Amazon": (["data structures and algorithms", "Java, C++ or Python", "object-oriented design",
                "problem solving"], ["distributed systems", "AWS", "system design basics"],
               "Bachelor's degree in CS or related field, graduating 2026"),
    "Microsoft": (["data structures and algorithms", "C++, C# or Java", "OOPs", "debugging"],
                  ["cloud (Azure)", "operating systems", "system design"], "B.Tech/M.Tech CS/IT/ECE, 2026"),
    "Zoho": (["C, C++ or Java", "OOPs", "problem solving", "SQL"], ["web development", "JavaScript", "Linux"],
             "Any degree; strong programming skills"),
    "Goldman Sachs": (["data structures and algorithms", "Java, C++ or Python", "probability and statistics",
                       "DBMS", "operating systems"], ["multithreading", "SQL", "financial markets interest"],
                      "B.E./B.Tech/M.Tech, 2026, CGPA 7.0+"),
}


def make_jd(company: str, spec: dict) -> tuple[str, str]:
    req, pref, elig = JD_SKILLS[company]
    fm = _front_matter({"doc_type": "jd", "company": company, "role": spec["role"], "year": 2026,
                        "source_url": "synthetic"})
    text = (f"{fm}\n\n# {company} — {spec['role']} (SYNTHETIC SAMPLE)\n\n"
            "> Synthetic job description for development. Not a real posting.\n\n"
            "## Responsibilities\n- Design, build and test software features with the team.\n"
            "- Write clean, maintainable code and take part in code reviews.\n"
            "- Debug production issues and improve performance.\n\n"
            "## Required skills\n" + "\n".join(f"- {s}" for s in req) + "\n\n"
            "## Preferred skills\n" + "\n".join(f"- {s}" for s in pref) + "\n\n"
            f"## Eligibility\n- {elig}\n")
    slug = company.lower().replace(" ", "_")
    return f"{slug}_jd.md", text


CS_NOTES: dict[str, tuple[list[str], str]] = {
    "os": (["os", "processes", "threads", "deadlock", "memory management", "scheduling"], """
## Processes and threads
A process is a program in execution with its own address space. A thread is a unit of execution inside a
process; threads share code, data and open files but have their own stack and registers. Context switching
between threads is cheaper than between processes.

## CPU scheduling
FCFS, SJF (optimal average waiting time, needs burst prediction), Round Robin (time quantum, good response
time) and priority scheduling (risk of starvation, fixed with ageing).

## Deadlock
Four necessary conditions: mutual exclusion, hold and wait, no preemption, circular wait. Prevention breaks
one condition; avoidance uses the Banker's algorithm; detection uses a wait-for graph.

## Memory management
Paging splits memory into fixed-size frames, removing external fragmentation. Virtual memory lets a process
use more memory than physically available; page replacement policies include FIFO, LRU and Optimal.
Thrashing happens when the system spends more time paging than executing.

## Synchronisation
A mutex allows one thread into a critical section and is released by its owner. A semaphore is a counter
that can allow several threads; binary semaphores behave like locks but have no ownership.

## Common interview questions
- Q: Process vs thread? A: Separate vs shared address space; threads are lighter to create and switch.
- Q: What is a race condition? A: Output depends on the timing of concurrent access to shared data.
- Q: What is thrashing? A: Excessive paging that drops CPU utilisation.
"""),
    "dbms": (["dbms", "normalization", "transactions", "indexing", "sql"], """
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
"""),
    "cn": (["cn", "osi", "tcp", "http", "dns"], """
## Models
OSI has 7 layers (physical, data link, network, transport, session, presentation, application). TCP/IP has
4 (link, internet, transport, application).

## TCP vs UDP
TCP is connection-oriented, reliable and ordered (three-way handshake, flow and congestion control).
UDP is connectionless and faster, used for DNS, video calls and gaming.

## What happens when you type a URL
DNS resolution, TCP handshake, TLS handshake for HTTPS, HTTP request, server response, browser renders HTML
and fetches CSS/JS/images.

## Addressing
IPv4 is 32-bit, IPv6 is 128-bit. Subnetting splits a network; NAT maps private to public addresses.

## Common interview questions
- Q: What is DNS? A: The system that maps domain names to IP addresses.
- Q: HTTP vs HTTPS? A: HTTPS is HTTP over TLS, so traffic is encrypted.
- Q: What is a MAC address? A: A 48-bit hardware address used in the data link layer.
"""),
    "oops": (["oops", "inheritance", "polymorphism", "encapsulation", "abstraction"], """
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
"""),
    "sql": (["sql", "dbms", "joins", "aggregation"], """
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
"""),
}

DSA_PATTERNS: dict[str, tuple[list[str], str, str, list[str]]] = {
    "sliding_window": (["sliding window", "arrays", "strings"],
                       "Contiguous subarray or substring problems asking for a max, min or count under a constraint.",
                       "Expand the right end; while the window breaks the constraint, shrink from the left; update the answer.",
                       ["Longest substring without repeating characters", "Minimum window substring",
                        "Maximum sum subarray of size k"]),
    "two_pointers": (["two pointers", "arrays", "sorting"],
                     "Sorted arrays, pairs or triplets with a target sum, in-place removal.",
                     "Start pointers at both ends (or both at the start) and move the one that improves the condition.",
                     ["3Sum", "Container with most water", "Remove duplicates from sorted array"]),
    "binary_search": (["binary search", "arrays"],
                      "Sorted data, or a monotonic yes/no condition over an answer range.",
                      "Keep lo/hi; check mid; discard the half that cannot contain the answer. O(log n).",
                      ["Search in rotated sorted array", "Koko eating bananas", "Allocate minimum pages"]),
    "bfs_dfs": (["bfs/dfs", "graphs", "trees"],
                "Connected components, shortest path in unweighted graphs, grid flood fill.",
                "BFS with a queue for levels/shortest steps; DFS with recursion or a stack for exploring components.",
                ["Number of islands", "Rotting oranges", "Course schedule"]),
    "dynamic_programming": (["dynamic programming", "recursion/backtracking"],
                            "Overlapping subproblems and optimal substructure: counts, min/max over choices.",
                            "Define the state, write the recurrence, pick base cases, then memoise or tabulate.",
                            ["Coin change", "Longest increasing subsequence", "Edit distance", "0/1 knapsack"]),
    "heaps_top_k": (["heaps", "sorting", "hashing"],
                    "k-th largest/smallest, top-k frequent, merging sorted streams.",
                    "Keep a heap of size k; push each item and pop when the size exceeds k. O(n log k).",
                    ["Kth largest element", "Top k frequent elements", "Merge k sorted lists"]),
}

HR_QA: list[tuple[str, str]] = [
    ("Tell me about yourself", "Two minutes: education, two strongest projects or skills, why this role."),
    ("Why do you want to join our company?", "Link the company's products or values to your skills and goals."),
    ("What are your strengths?", "Pick two relevant to the role and give a one-line example for each."),
    ("What is your biggest weakness?", "A real but fixable weakness and what you are doing about it."),
    ("Where do you see yourself in five years?", "Growing in depth in this field, taking more ownership."),
    ("Describe a time you worked in a team", "Use STAR: situation, task, your action, measurable result."),
    ("Tell me about a conflict with a teammate", "Focus on listening, finding common ground and the outcome."),
    ("Describe a failure and what you learnt", "Own it, explain the lesson, show what changed afterwards."),
    ("Why should we hire you?", "Match two or three of your strengths to the job's requirements."),
    ("Are you willing to relocate?", "Answer honestly; for service companies, flexibility is valued."),
    ("Are you comfortable with night shifts?", "Answer honestly and mention any constraint politely."),
    ("What do you know about our company?", "Founding, main products, recent news, and why it interests you."),
    ("How do you handle pressure?", "Give a deadline example: how you planned, prioritised and delivered."),
    ("What motivates you?", "Learning, solving real problems, seeing users benefit from your work."),
    ("Describe a time you showed leadership", "STAR example where you organised or unblocked others."),
    ("Have you taken initiative beyond your coursework?", "Hackathons, open source, clubs, self-learning."),
    ("What are your salary expectations?", "As per company standards for freshers; show flexibility."),
    ("Do you have other offers?", "Be honest; show genuine interest in this company."),
    ("How do you keep learning new technologies?", "Name concrete resources and a recent thing you learnt."),
    ("Do you have any questions for us?", "Ask about the team, training, or what success looks like in year one."),
]


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    for company, spec in COMPANIES.items():
        for n in (1, 2, 3):
            name, text = make_experience(company, spec, n)
            write(OUT / "experience" / name, text)
        name, text = make_jd(company, spec)
        write(OUT / "jd" / name, text)
    for subject, (tags, body) in CS_NOTES.items():
        fm = _front_matter({"doc_type": "cs_notes", "subject": subject, "topic_tags": tags,
                            "source_url": "synthetic"})
        write(OUT / "cs_notes" / f"{subject}.md", f"{fm}\n\n# {subject.upper()} notes (SYNTHETIC SAMPLE)\n{body}")
    for slug, (tags, when, how, problems) in DSA_PATTERNS.items():
        fm = _front_matter({"doc_type": "dsa", "pattern": slug.replace("_", " "), "topic_tags": tags,
                            "source_url": "synthetic"})
        text = (f"{fm}\n\n# Pattern: {slug.replace('_', ' ')} (SYNTHETIC SAMPLE)\n\n## When to use\n{when}\n\n"
                f"## Template\n{how}\n\n## Well-known problems\n" + "\n".join(f"- {p}" for p in problems) + "\n")
        write(OUT / "dsa" / f"{slug}.md", text)
    fm = _front_matter({"doc_type": "hr", "topic_tags": ["behavioural", "hr"], "source_url": "synthetic"})
    qa = "\n\n".join(f"## {q}\nHow to answer: {a}" for q, a in HR_QA)
    write(OUT / "hr" / "hr_questions.md", f"{fm}\n\n# Common HR questions (SYNTHETIC SAMPLE)\n\n{qa}\n")
    print(f"Wrote {sum(1 for _ in OUT.rglob('*.md'))} sample files to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
