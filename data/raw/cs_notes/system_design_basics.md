---
doc_type: cs_notes
subject: system design
topic_tags: [system design, scalability, caching, databases]
source_url: https://github.com/donnemartin/system-design-primer
contributor: 'PlacementPilot (original summary; further reading the System Design Primer, CC BY 4.0)'
---

# System design basics for freshers

## Scaling
- Q: Vertical vs horizontal scaling? A: Vertical scaling adds more CPU or RAM to one machine; simple but limited and a single point of failure. Horizontal scaling adds more machines behind a load balancer; it scales further but needs stateless services and distributed data.
- Q: Latency vs throughput? A: Latency is the time for one request; throughput is how many requests are handled per unit time. Aim for maximal throughput with acceptable latency.
- Q: Availability vs consistency? A: Availability means every request gets a response; consistency means every read sees the latest write. Under a network partition you must trade one for the other (CAP theorem). Many web apps choose eventual consistency.
- Q: What does 99.9% availability mean? A: About 8.8 hours of downtime per year (roughly 43 minutes a month). 99.99% is about 53 minutes per year.

## Caching
- Q: Why use a cache and where? A: To serve frequent reads from fast memory instead of the database. Caches exist in the browser, CDN, application (Redis, Memcached) and database layers.
- Q: Cache-aside vs write-through vs write-back? A: Cache-aside: the app reads the cache, falls back to the database and fills the cache. Write-through: writes go to cache and database together (consistent, slower writes). Write-back: writes go to the cache and are flushed later (fast, risk of loss).
- Q: Name cache eviction policies. A: LRU (least recently used), LFU (least frequently used), FIFO and TTL-based expiry.
- Q: What is cache invalidation and why is it hard? A: Removing or updating cached data when the source changes. Stale data appears if you miss an update, so TTLs and write-through patterns are used.

## Data
- Q: How do you scale a database? A: Add read replicas for read-heavy loads, cache hot data, index well, then shard (partition) by a key such as user id when one machine cannot hold the writes or data.
- Q: What is consistent hashing? A: A hashing scheme where adding or removing a server moves only a small fraction of keys, used in distributed caches and databases.
- Q: What is a message queue and why use it? A: A buffer (Kafka, RabbitMQ, SQS) between producers and consumers. It decouples services, smooths traffic spikes and enables asynchronous processing such as sending emails.

## Services
- Q: Monolith vs microservices? A: A monolith is one deployable application; simpler to build and test early on. Microservices split features into independently deployable services; they scale and deploy separately but add network calls, monitoring and data-consistency complexity.
- Q: What is rate limiting? A: Restricting how many requests a client can make in a time window (token bucket, sliding window) to protect services from abuse and overload.
- Q: How do you design a URL shortener? A: Requirements (shorten, redirect, custom alias, expiry), an API (POST /shorten, GET /{code}), generate a unique short code (base-62 of an id or a hash), store code → URL in a key-value store, cache popular codes, return 301/302 redirects, and estimate scale for storage and reads.
- Q: How should you approach any system design question? A: Clarify functional and non-functional requirements, estimate scale, define the API, sketch high-level components, design the data model, then deep-dive bottlenecks (caching, sharding, queues) and discuss trade-offs.
