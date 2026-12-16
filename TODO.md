# TODO

Lightweight backlog for things noticed but not yet acted on, so they don't get lost.

## Sextans Sight

- **Update the "FDP Migration" plan: Sight no longer uses GraphDB.** (Mark, 2026-12-16.)
  `FDP_Migration/sextans_migrate.py` and its README are written for GraphDB: the script talks to
  GraphDB's REST API and refuses to run without a `127.0.0.1:<port>:7200` port binding in the
  compose file. Sight now runs on Virtuoso, and since 2026-12-16 Virtuoso has no host port at
  all and sits on an internal Docker network. So a Virtuoso version has to reach the store
  another way, e.g. `docker compose exec virtuoso isql ...` or a short-lived container on the
  install's backend network. Still missing from before: moving an *existing* GraphDB-era Sight
  install's data to Virtuoso, and upgrading old installs on older MongoDB majors.

- **A version of the FDP that drops MongoDB and keeps its data in Virtuoso instead.** (Mark,
  2026-12-16.) Goal: a smaller CVE surface. `mdb` is 76 of the 119 rows in the 2026-12-16
  register (1 CRITICAL, 29 HIGH), more than all the other images together, and it is a
  general-purpose Debian/Ubuntu-based image to scan and patch every time. Not necessarily the same
  Virtuoso instance as the metadata, but the same `fairdatasystems/virtuoso` image, so one image
  less to scan and patch. Work on the FDP fork (`markwilkinson/FAIRDataPoint`,
  `feature/virtuoso-repository`). Size of the job, from the fork's source (2026-12-16): 12 Spring
  Data `MongoRepository` interfaces (users, memberships, API keys, settings, index settings,
  metadata schemas and drafts, resource definitions, metadata state, saved search queries, index
  entries, events), plus the per-resource access-control lists stored through
  `spring-security-acl-mongodb`, plus the Mongock data migrations. Each needs an RDF/SPARQL
  equivalent, and the ACLs need a replacement ACL store. This is a deliberate long-lived fork:
  the FDP core team (in daily contact with Mark) has no plan to drop Mongo, and at most may move to
  PostgreSQL, which would swap one database dependency for another rather than reduce them. Mark
  accepts the cost of keeping the fork in step with upstream. To keep that cost down, keep the
  change behind the existing repository interfaces where possible, so upstream merges touch as
  few files as possible.

## Sextans Fix

- **Recommend/enforce deletion of processed CSV and RDF files after a successful load.**
  Raised during a pentest session (2026-09-09): `Sextans-Fix/data` holds the source CSV and the
  generated `triples/*.nq` output at rest for as long as the operator leaves them there, and the
  folder is intentionally world-readable/writable (`chmod -R o+rwX`, needed so the fixed-UID
  `cde-box-daemon`/`yarrrml-rdfizer` containers can read/write it). `Fix-install/README.md` now
  recommends deleting these files once data is confirmed loaded into Virtuoso, but nothing
  enforces or automates it yet. Consider: an optional cleanup step in `t.rb`/`transform-cdev2.rb`
  after a confirmed-successful write, or a documented cron/manual habit -- decide once there's a
  concrete need.

- **Clean up per-type scratch directories in `yarrrml-rdfizer`.** Explicitly deferred (2026-09-09)
  when per-type isolation was added (each type now gets its own `/mnt/data/<type>/{tmp,triples}`,
  including the smoke test's own `_smoketest` type and every custom datatype) -- old chunk files
  in each type's `tmp/` get wiped at the *start* of that type's next run, but nothing removes a
  type's directory entirely if that type stops being used (e.g. a custom datatype gets removed,
  or renamed). Not urgent -- these are small text files -- but worth a real answer once the number
  of custom types in active use grows.
