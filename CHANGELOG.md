# Changelog

All notable changes to Sextans Suite are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added: Health-RI configuration; the FDP no longer calls itself a Data Service (2026-12-17)

- **`FDP_Configs/HealthRI/run-healthri-configuration.sh`** configures a Sight FDP with the
  Health-RI Core metadata schema v2.1.0, the alternative to the ERDERA configuration. It loads
  Health-RI's own SHACL bundles unmodified and follows their `Properties.yaml`: seven schemas
  (Resource, Dataset, Catalog, Distribution, Dataset Series, Data Service, Table Group) and five
  resource definitions (Analytics Distribution, Dataset Series, Sample Distribution, Variable,
  Data Service). It can safely be run again.
- **Both configuration scripts now stop the FDP typing its own root record as `dcat:DataService`
  and `dcat:Resource`.** It is typed only `fdp-o:FAIRDataPoint` and `fdp-o:MetadataService`. The
  ERDERA script's earlier attempt at this changed nothing, because the stock Metadata Service
  schema still extended Data Service. Now that schema extends nothing, carries the root's own
  fields, and the root is saved again so the FDP recomputes its types.
- **Fixed: the ERDERA script crashed half-way since 2026-12-02** (a line defining `catalog` was
  lost). It stopped before linking Biobank, Patient Registry, Guideline and the top-level Data
  Service to the Catalog, and before linking the Data Service to the Distribution. FDPs
  configured in that period lack those links.
- **Fixed: the ERDERA script made the stock Resource schema concrete** (it was abstract).
- Tested on fresh Sight installs (`feature/mongo-free` images of 2026-12-17): each script ran
  cleanly, the root lost its DCAT types, the schemas and links came out as specified, and
  Distributions are typed only `dcat:Distribution`.
- **Mark Wilkinson** asked for the Health-RI configuration and insisted on breaking the root from
  `dcat:DataService`, because that type breaks downstream tools.

### Changed: Sextans Sight installs without MongoDB (2026-12-16, branch `feature/mongo-free`, not yet released)

- **New installs run `fdpserv3`, an FDP with MongoDB removed.** Its users, settings, schemas and
  access rights live in a second Virtuoso, the `store` service. It runs the same pinned image as
  `virtuoso`, holds no RDF, and the FDP uses it over SQL only. It is on the internal back-end
  network only, publishes no port, and has its own generated `dba` password (`STORE_PASS` in
  `.env`). The `mongo` service, its two volumes and `Mongo_Pass` are gone; the store has one
  volume, `{PREFIX}-store`. One fewer image to scan: `mdb` was 76 of the 119 rows in the
  vulnerability register.
- `security-patch.sh` builds `fdpserv3` from `markwilkinson/FAIRDataPoint` branch
  `feature/mongo-free`. It still builds `fdpserv2` and `mdb` for sites that have not yet moved
  their Mongo data. It also writes `Security/image-pins.txt`, listing every pinned image, because
  the install templates no longer name those two.
- Held back until the Mongo-to-Virtuoso importer for existing sites is ready, so both are
  released together.
- Tested with throwaway installs of the full installer. The configuration step seeded the store
  and ran the RDF migrations, production then started without re-running them, and users, a new
  catalog and its access rights survived `docker compose down`/`up`. The store could not reach
  the internet. That test found an FDP bug that emptied the store on every shutdown, fixed in
  `fdpserv3` before release.
- **Images for testing published on 2026-12-17** (tag `2026-12-17`, pinned by digest in this
  branch's templates and in `Security/image-pins.txt`). All eight passed the boot check; the
  scans add one finding, `fdpserv3`'s `guava` HIGH, the same one `fdpserv2` has (see
  `VULNERABILITY_TRIAGE.md`). A fresh install from the published images passed the same checks
  as above, including publishing a catalog and a full restart.
- **Mark Wilkinson** decided to drop MongoDB for a separate Virtuoso. He chose the image name
  `fdpserv3`, and decided to hold the release until existing sites can migrate.

### Changed: Fix and Sight back-end networks are internal (2026-12-16)

- **The `{PREFIX}-backend` network is now `internal: true` in Fix, Sight and both bootstrap
  templates**, so Virtuoso, MongoDB, `caresm` and `yarrrml-rdfizer` have no route to the
  internet and nothing on that network can publish a port. Containers that need the outside
  world are also on a second, ordinary network: in Fix the daemon (`{PREFIX}-egress`, for its
  `git pull` of the mappings), in Sight the FDP and its client (already on the default network).
- Tested with throwaway installs. In Fix, the git pull, the smoke test and a load worked, and
  `caresm`, `yarrrml-rdfizer` and Virtuoso could not reach the internet. In Sight, the FDP home
  page and API answered 200, and Virtuoso and MongoDB could not reach the internet.
- **Mark Wilkinson** asked whether the back end needed `internal: true`, and decided to apply it
  to both.

### Fixed: loading into Virtuoso lost or duplicated data on large datasets (2026-12-16)

Found while checking the issue #6 fix on a 5,000-row dataset, after the transform itself had
worked.

- **The upload had the same 60 s timeout and silent retry as #6.** The daemon's Digest-auth
  client (`http_utils.rb`) now waits up to 6 h and never re-sends a request.
- **PUT left some records partly loaded.** Virtuoso applies a PUT's "replace this graph" to each
  internal batch of the body, so a record whose lines crossed a batch boundary lost its first
  part. 85 of 5,000 records arrived with 1 to 46 of their 52 quads. The daemon now POSTs
  instead, in batches of 20,000 lines, because one 78 MB POST failed with a Virtuoso
  "Transaction deadlock". A batch that hits a deadlock is retried up to 3 times.
- **Triples without a graph went to Virtuoso's `urn:dummy` and were never cleared.** That was
  130,000 per 5,000-row load: 11 CARE-SM-2 triples maps have no graph. The new
  `nquads_graph.rb` gives these lines the install's own graph (`TRIPLESTORE_GRAPH`, e.g.
  `urn:acme-sextans-fix`), which is replaced on every load. `urn:dummy` is cleared. The mapping
  itself will be fixed in CARE-SM-2 (handoff written there).
- **A failed load no longer empties the store.** Previously the store was cleared first, so a
  failed upload left it empty or half-written, and the daemon still answered 200. Now:
  - the new data is uploaded alongside the old;
  - graph-less triples go into a staging graph, moved into the install graph with SPARQL `MOVE`;
  - the previous load's graphs are cleared only after every batch has succeeded.
  If a batch fails, the graphs this run had added are removed, the previous data stays, and the
  trigger answers 500.
- Tested on a throwaway Fix install with the 5,000-row Diagnosis set:
  - First load: 5000 records × 52 quads, install graph 130,000, `urn:dummy` 0.
  - Repeat load: the same counts, with the previous 5000 graphs replaced.
  - Forced failure at batch 10: HTTP 500, the same 5000 graphs with the same quad counts as
    before, the install graph unchanged, no staging graph left behind.
- **Mark Wilkinson** decided to fix the graph-less triples in the CARE-SM-2 mapping as well, as
  part of the model changes he was already planning.

### Changed: Virtuoso no longer has a host port, in Fix or Sight (2026-12-16)

- **Removed `127.0.0.1:<VIRTUOSO_PORT>:8890` from the Fix, Sight and both bootstrap compose
  templates** (and their `Security/` masters). Nothing used it: every container, and the Sight
  installer's config step, reaches Virtuoso over the Docker network. It existed only for the
  README's browser checks (Conductor, `/sparql-auth`), and the READMEs wrongly said it was
  disabled after installation.
- **Both installers no longer ask for a Virtuoso port.** The Fix installer now applies its
  browser-blocked-port check to the transformation trigger port instead, the one people open in
  a browser.
- **README "Checking and querying your data" sections rewritten** around
  `docker compose exec virtuoso isql`, run as `dba`.
- Tested with real throwaway installs of both. Fix: transformation loaded over the Docker
  network, and the README's record-count query worked. Sight: FDP served through its client,
  and the README query listed the stored metadata.
- **Mark Wilkinson** questioned why Fix exposed the port at all, which started this, and asked
  for the same check on Sight.
- Not changed: `FDP_Migration/sextans_migrate.py` still expects a GraphDB port binding. It
  predates Virtuoso and does not work with it either way (see the open migration tooling gap).

### Fixed: issue #6 real root cause (2026-12-16)

- **The transform was started twice by the daemon's own HTTP client, not by a browser.** `cdeb2`
  called `yarrrml-rdfizer` with a plain `RestClient.get`: Net::HTTP's default 60 s read timeout,
  plus its silent one-time retry of idempotent requests, re-sent the GET on any dataset taking over
  60 s. The second run read the source CSV that the first had already overwritten with a 200-row
  chunk, deleted the first run's chunk files (the `ENOENT`), and returned 200. So only about 200 rows
  reached Virtuoso, with no error shown. The 2026-11-26 run lock could not catch this, because both
  requests came from inside one run. Reproduced against `yrml:2026-12-03`, with the reporter's exact
  log pattern (6,000 rows in, triples for 400 out).
- **`cdeb2`** (`transform-cdev2.rb`): calls to `yarrrml-rdfizer` never retry and wait up to 6 h;
  the `caresm` call also waits up to 6 h. If the CARE transform fails, Virtuoso is no longer cleared
  and reloaded, so the last good data stays.
- **`yrml`** (`t.rb`): a second run on the same source CSV is refused with 409. The source CSV is now
  restored even when a run fails; before, a failed run left a user's custom CSV as a 200-row chunk
  and the next run overwrote the backup. Log lines now appear in order (`$stdout.sync`).
- The reporter's follow-up, that they triggered the run only once with `curl`, is what disproved
  the browser double-fire explanation. **Mark Wilkinson** relayed it and asked for a fresh look
  rather than accepting the earlier closure.

### Security (2026-12-03 rebuild/rescan)

- **All seven images rebuilt, rescanned and re-pinned (`fairdatasystems/*:2026-12-03`).** Register
  145 -> 110 rows; no reachable CRITICAL. `fdpserv2` 11 HIGH -> 1, `cdeb2` 6 -> 0, `care2` 2 -> 0,
  `yrml` 12 -> 10. Details: `Sextans/Security/VULNERABILITY_TRIAGE.md`, "2026-12-03 re-scan review".
- **Fixed a pipeline bug that left OS packages stale.** `security-patch.sh` built with Docker's layer
  cache, so the images' `apk upgrade` steps never re-ran and OpenSSL, BusyBox and git fixes already in
  Alpine never reached `cdeb2`/`care2`/`yrml`/`fdpserv2`. Builds now use `--pull --no-cache`. This
  also showed the 2026-11-26 "git fix not yet in Alpine" `TRACK` decision was wrong; removed.
- **`fdpserv2`** now builds from the fork brought up to date with upstream FDP (see below), plus a
  `lz4-java` 1.11.1 -> 1.11.4 override (1 HIGH + 4 DoS CVEs). **`cdeb2`**: `addressable >= 2.10.0`
  (12 findings). **`yrml`** `cross-spawn` CRITICAL reviewed: Windows-only, `NOT REACHABLE`.
- Open: `yrml`'s base image (Alpine 3.19, JDK 22) is out of support -- move to a supported base next.
- **Mark Wilkinson** approved the no-cache pipeline fix and both dependency bumps, and logged the
  pipeline back in to Docker Hub when the first push was refused.

### ERDERA metadata model: fixes and Health-RI alignment (2026-12-01/02)

New installs only (`Sextans/FDP_Configs/ERDERA_Base/`). How existing ERDERA FDPs get these changes
is still to be decided (see the open questions in `ERDERA_vs_HealthRI_report.md`).

- **`do_erdera_configuration.rb` now installs `distribution.shacl` and `catalog.shacl`.** Neither
  was ever installed, so Distributions were validated against the stock FDP schema *plus* the whole
  ERDERA Resource shape (theme, keyword, language, publisher, contactPoint all mandatory on every
  Distribution). Distribution no longer extends Resource (DCAT 3; Health-RI does the same).
  `distribution.shacl` declares title and license (mandatory), description (optional, as in
  Health-RI; the ERDERA Benchmarking Algorithm treats its absence as a special case), the VP flag,
  and the remaining DCAT 3 Distribution properties as options. `accessURL` stays 1..*, deliberately
  allowing fail-over URLs (Health-RI allows only one).
- **Fixed the HealthDCAT-AP namespace.** `healthdcatap:` was bound to
  `http://data.europa.eu/healthdcat-ap#`; HealthDCAT-AP R7/R8 and Health-RI use
  `http://healthdataportal.eu/ns/health#`, so ERDERA's `healthCategory`/`healthTheme` were not the
  HealthDCAT-AP properties at all. The fixed `RareDiseaseData` health category did not exist either;
  categories are now chosen from the 17-term EHDS Art. 51 vocabulary (production host).
- **Health properties are optional on Dataset, mandatory on Biobank and Patient Registry.** Not all
  ERDERA datasets are health data (UniProt is joining). Biobank and Patient Registry schemas now
  extend Dataset (records typed `ejp:X` + `dcat:Dataset` + `dcat:Resource`), make health category,
  health theme, spatial coverage and personal data mandatory via constraint-only shapes, are linked
  from Catalogs with `dcat:dataset` instead of `dct:hasPart`, and can hold Distributions
  (`dcat:distribution`). Guideline is unchanged.
- **Example IRIs moved out of field labels.** The FDP web client lower-cases `sh:name` after the
  first letter, so copied examples (`…/code/eu`, `…#healthdata`) failed validation; they now live in
  `sh:description`, which is shown unchanged.
- **FDP bug found and fixed in the fork:** deleting a Catalog whose child types share a link
  predicate (ERDERA's always did, via `dct:hasPart`) aborted part-way and left the Catalog
  undeletable. Fixed in `markwilkinson/FAIRDataPoint` (`GenericMetadataService.delete`, with
  regression tests) and offered upstream as
  [FAIRDataTeam/FAIRDataPoint#1084](https://github.com/FAIRDataTeam/FAIRDataPoint/pull/1084).
- **`fdpserv2` source moved to current upstream FDP (fork `feature/virtuoso-repository` @
  `58d58eb8`).** The branch the security pipeline clones had fallen 163 commits behind upstream
  `master` (and predated upstream's project restructure). It now carries current upstream plus the
  fork's changes re-applied: Virtuoso repository type and Mongo auth (the open upstream PRs
  #983/#980), OS-package upgrades in the image, upstream CI workflows removed, and the delete fix.
  The Spring Boot 4.1.3 security bump was dropped because upstream is on **4.2.0**. Moved by a
  replacement ("ours") merge, so no history was rewritten. Checked on a sandbox Sextans Sight
  (starts on existing data from the previous version, ERDERA checks pass) and with upstream's full
  test suite (469 tests). Built and scanned as `fdpserv2:2026-12-03` (see Security below).
- **Reports:** `EJP_ERDERA_Shipped_vs_Declared_report` (md/html/csv) reframed as ERDERA SHACL vs.
  the EJP-RD v1.0 ShEx specification, with corrections; new `ERDERA_vs_HealthRI_report` (md/html/csv)
  assessing how far existing ERDERA FDPs are from the Health-RI v2.1.0 schema; local copy of the
  Health-RI FDP SHACL bundles in `FDP_Configs/HealthRI/` (CC-BY-4.0, see `PROVENANCE.md`).
- Verified with pySHACL against the merged shapes and end-to-end on a sandbox ERDERA FDP (including
  the web form). **Mark Wilkinson** questioned what the first report meant by "the documentation",
  which led to its reframing; set Health-RI as the intermediate target; caught that the health
  properties had wrongly been mandatory for all Datasets; made the design calls above (Distribution
  fields, fail-over access URLs, Biobank/Registry as Datasets, `dcat:dataset` links, owner-chosen
  health categories); found the label lower-casing while testing the web form; and asked for the
  FDP fork to be brought up to date with upstream before patching it.

### Security (2026-11-26 rebuild/rescan)

- **Took every *reachable* CRITICAL in the suite to zero.** A full seven-image rebuild/rescan
  surfaced 8 new CRITICALs in `fdpserv2` (Spring-webmvc, Tomcat-embed, Netty -- all
  Spring-Boot-managed). Fixed by bumping `spring-boot-starter-parent` 4.1.0 -> 4.1.3 in the
  `markwilkinson/FAIRDataPoint` fork `fdpserv2` builds from -- a patch-level bump that carries only
  the fixed dependency versions (verified against the 4.1.3 BOM: spring-framework 7.0.11,
  tomcat-embed 11.0.27, netty 4.2.20), deliberately *not* merging upstream's entangled behavioral
  changes. `fdpserv2`: 8C/20H -> 0C/11H. The only CRITICAL left in the suite is `mdb`'s
  `CVE-2025-68121`, which is `NOT REACHABLE` (inert Go tooling MongoDB never invokes).
- **Patched the owned Sinatra-app gems in `cdeb2` and `yrml`.** Bumped both Gemfiles to
  `sinatra >= 4.2.2` (pins `rack-protection 4.2.2`) and `puma >= 8.1.3`, regenerating each lockfile
  in the image's own build base. This also corrected a mis-classification: `yrml`'s gem findings
  had been `wrapper -> TRACK`, but `yarrrml-rml/Gemfile` is as much ours as the daemon's, so they
  are `owned -> PATCH` and are now fixed.
- **Disposition accuracy:** `cdeb2`'s three `git` CVEs moved PATCH -> `TRACK` (the fixed
  `git 2.54.1-r0` isn't in Alpine 3.24/main yet, so there's nothing for us to patch to until Alpine
  ships it); four stale Spring/Tomcat `REVIEW` entries were pruned from `build_register.py` (cleared
  by the Spring Boot bump). Remaining HIGHs are transitive Java deps (rmlmapper/FDP fork) and
  Tier-3 `mdb` tooling -- deferred, documented in `Security/VULNERABILITY_TRIAGE.md`
  ("2026-11-26 re-scan review").

### Changed

- **The security pipeline now scans at every severity, with two new build gates.** `security-patch.sh`
  drops the CRITICAL/HIGH Trivy filter on the published scans; `parse-security-scans.rb` records OS
  findings at CRITICAL/HIGH/UNKNOWN (UNKNOWN catches unscored advisories like the eMudhra CA bundle)
  and language/gem findings at **every** severity (a gem MEDIUM can be directly reachable). Two gates
  abort the run before an image is pushed: a **boot-check** (the image must actually start) and a
  **CA-check** (the image must not trust the compromised `emSign ECC Root CA - G3`). The vulnerability
  register grew from 86 to 160 rows as the previously-filtered MEDIUM/LOW/UNKNOWN findings became
  visible. Ported from Severance.
- **`build_register.py` disposition logic reworked.** Precedence is now researched `(image,cve)` >
  researched `cve` > package-wide rule > a prior **human** decision > shadowed > `(exposure, control,
  has_fix)` default; a row whose Notes are a generated default is recomputed each run, so an improved
  default or new research can finally replace a stale auto-default (previously the existing register
  row always won). Defaults now split on whether a fix exists: an owned-image finding with no
  published fix is `TRACK`, not `PATCH` ("nothing to patch to"). This moved `fdpserv2`'s two
  no-fix `lz4-java` findings from PATCH to TRACK.
- **The deployment compose templates now pin each image by content digest** (`fairdatasystems/<name>:<date>@sha256:<digest>`),
  not by tag alone. A tag can be silently re-pointed by anyone who gains registry push access; a digest can't,
  so Docker refuses an image whose bytes don't match -- a direct response to the Vantage6 registry compromise
  of Mar–Apr 2026, where malware was pushed under existing tags. `security-patch.sh` now reads each image's
  digest from `.RepoDigests` after pushing it and aborts the whole run if any image has no digest (no silent
  tag-only fallback). Ported from Severance. Mark flagged that the suite had already moved to digest-based
  pulls, which caught that the freshly regenerated templates would otherwise have shipped tag-only.
- **All seven images (`virtuoso`, `fdpserv2`, `fdpclient`, `mdb`, `cdeb2`, `care2`, `yrml`) rebuilt, rescanned
  and re-pushed under the `2026-11-08` tag, and the compose templates re-pinned to their new digests.**
  `virtuoso` and `fdpclient` scan completely clean (no recorded findings); `care2` and `cdeb2` carry zero
  CRITICAL/HIGH (only lower-severity gem findings, newly visible under every-severity scanning). The remaining
  CRITICAL/HIGH are confined to `mdb` (30), `fdpserv2` (28) and `yrml` (12), each dispositioned in
  `vulnerability-register.csv`; see `Security/VULNERABILITY_TRIAGE.md` ("2026-11-08 re-scan review") for the
  per-finding reasoning.
- The vulnerability register's `ACCEPT` decision is now called `NOT REACHABLE` (same meaning: the vulnerable
  code can't be reached in our deployment). Partners would read "accepted" as "known risk, tolerated", which
  it never meant. The 29 existing rows were relabelled (no other change; no rescan), and the partner legend
  now says plainly that the 28 Tier-3 rows rest on a per-component judgment rather than per-CVE research.
  Same rename as in Severance (2026-11-08). Mark's call.

### Added

- **Published partner-facing vulnerability transparency documentation.** `Security/VULNERABILITY_TRIAGE.md`
  now opens with a "For partners: how to decide whether to deploy a given image" section explaining,
  in plain terms, what the `Decision` column in `vulnerability-register.csv` means for a deploy
  decision, where to find the raw per-image/per-date Trivy scan backing it, and how to read
  `ExposureTier`. Linked from the top-level README and from the "Securing your server" section of
  both `Fix-install/README.md` and `Sight-install/README.md` -- previously this documentation
  existed but wasn't linked from anywhere a partner would actually find it.

### Fixed

- **`cdeb2` carried 35 CRITICAL/HIGH findings that were entirely build-time cruft; now 0.** Its
  Dockerfile is now a multi-stage build: the compiler toolchain, and the second (Alpine) Ruby that
  `ruby-dev` pulled in purely for build headers, stay in a builder stage, and the runtime image
  copies only the compiled gems plus the handful of shared libraries `ldd` shows they load. All 35
  CRITICAL/HIGH findings (every one a build-toolchain or Alpine-ruby-package CVE) dropped to zero;
  the image still boots and runs identically. Only lower-severity gem findings (addressable, json,
  nokogiri), newly visible under every-severity scanning, remain.
- **`cdeb2` and `yrml` no longer trust the compromised `emSign ECC Root CA - G3`.** Although rebuilt
  after the fix date, both still shipped the compromised eMudhra CA because the corrected Alpine
  `ca-certificates-bundle` (20261020-r0) isn't in their base releases' repos yet (Alpine 3.24 / 3.19),
  so `apk upgrade` couldn't remove it. Their Dockerfiles now strip that one CA from the OS trust
  bundle directly (`strip-compromised-ca.sh`); verified the images still trust ordinary public CAs.
  A pipeline CA-check now fails the build if any image trusts it.
- **Pre-auth multipart denial-of-service in the `cdeb2` and `yrml` Sinatra services.** Both pinned
  rack 3.2.6, whose multipart parser retains the full parsed body in its scan buffer
  (`GHSA-5v64-555j-wjxm`, HIGH -- enough to exhaust a small container's memory). Sinatra merges
  `request.params` (including a parsed multipart body) before any route runs, and classic-style apps
  enable `Rack::MethodOverride`, which reads the body earlier still -- so the parser was reachable
  before any application logic. Neither advisory is in the GitHub/OSV databases, so Dependabot never
  proposed the bump. Fixed by bumping rack to `>= 3.2.8` in both `Daemon/` and `yarrrml-rml/`,
  disabling `method_override` (neither app uses `_method`), and adding a `RefuseMultipart` Rack
  middleware that returns 415 for any `multipart/*` body -- taking the whole multipart parser off the
  reachable surface, since neither service has a multipart route (both are GET-only). Mirrors the fix
  already shipped in Severance. Mark identified both apps as carrying the same exposure found there.
- **`care2` (CARE-SM-2 Toolkit) shipped an unpatched Alpine OS layer.** Its Dockerfile never ran
  `apk upgrade` at all, unlike the other owned images -- found while re-triaging the 2026-11-06
  scan. Fixed upstream in `CARE-Semantic-Model-Version-2` (Toolkit bumped to 2.1.1), rebuilt,
  rescanned clean (was 1 CRITICAL + ~18 HIGH, all OS-layer), and re-pushed under the same
  `fairdatasystems/care2:2026-11-06` tag.
- **`build_register.py`'s `MANUAL_DECISIONS` could silently misapply a disposition researched for
  one image to a different image reporting the same CVE.** Concretely: `CVE-2026-31789` was marked
  `RESOLVED` globally based on evidence specific to `fdpclient`'s fix; when the same CVE later
  appeared in `care2` (still genuinely unpatched there), the register wrongly inherited `RESOLVED`.
  Fixed by letting `MANUAL_DECISIONS` take an `(image, cve)` key that overrides the CVE-only one,
  and removed the two stale global entries that caused this (both already covered on their own by
  the "a CVE drops out of the register once it's gone from an image's scan" mechanism).
- **Sextans Fix: data folder permissions no longer apply only at install time.** `install-sextans-fix.sh`
  previously ran `chmod -R o+rwX` on `Sextans-Fix/data` once, during installation, to let the
  fixed-UID `cde-box-daemon`/`yarrrml-rdfizer` containers read and write a folder owned by the host
  user. Any CSV/YARRRML dropped into that folder afterwards -- including a `data/custom/` folder
  the user creates themselves for a custom datatype -- never got the same treatment, which could
  make a transformation fail to find a newly-added file. The installer now also sets a default ACL
  on `data/` (when the `acl` package is available) so new files and folders inherit the same
  permissions automatically; it prints a warning with the manual `chmod` workaround when `setfacl`
  isn't available. Documented in `Fix-install/README.md`.

## [3.2.0] - 2026-09-21

### Documentation

- Fix and Sight READMEs now explain that Virtuoso Conductor's SPARQL box (Linked Data > SPARQL)
  returns no rows -- even when logged in as `dba` -- because of the anonymous-read lockdown, list the
  authenticated ways to query (`/sparql-auth`, ISQL, `curl --digest`), and warn against restoring
  anonymous read access to make it "work".

### Changed

- **Sextans Virtuoso image now uses the `-alpine` variant** (`openlink/virtuoso-opensource-7:7.2.17-alpine`),
  patched with `apk upgrade`. It is much smaller than the Ubuntu image, and the Ubuntu builds from
  `7.2.17-r25` onward ship without `/var/lib/dpkg`, so they could not be patched with `apt` at all
  (and Trivy could not see their OS packages). `security-patch.sh` also now runs under `set -e`, so
  a failed patch step stops the run instead of pushing an unpatched image.

- **GraphDB-era variable names renamed to triplestore-neutral ones**, since both Fix and Sight run on Virtuoso:
  `.env` keys `GraphDB_User`/`GraphDB_Pass`/`GRAPHDB_REPONAME` are now `TRIPLESTORE_USER`/`TRIPLESTORE_PASS`/`TRIPLESTORE_GRAPH`
  (matching Severance's names); installer variables `GDB_PORT`/`GRAPHDB_PASSWORD` are now `VIRTUOSO_PORT`/`VIRTUOSO_PASSWORD`;
  compose-template placeholders `{GDB_PORT}`/`{GDB_PASS}` are now `{VIRTUOSO_PORT}`/`{VIRTUOSO_PASS}`. The installers still accept
  the old `GDB_PORT`/`GRAPHDB_PASSWORD` if set in the environment, and `Daemon/transform-cdev2.rb` still reads the old `.env` keys as a
  fallback, so an existing Fix install keeps working if only the `cdeb2` image is updated. An existing install's own compose file and
  `.env` are not rewritten -- they keep the old names until reinstalled. The stale GraphDB example endpoints in the `exemplar_env`
  files now show Virtuoso's.

- `parse-security-scans.rb` now writes a header-only CSV for an image with no CRITICAL/HIGH findings (previously it wrote nothing), so a clean scan is distinguishable from a missing one.

### Removed

- **Beacon is no longer built, patched, or scanned.** `security-patch.sh` no longer touches
  `pabloalarconm/beacon-api4care-sm`, and the commented-out `beacon_count` service and its
  `BEACON_PORT` prompt are gone from the Fix compose templates and installer. That form of Beacon
  will not be used again: Beacon v2 for CARE-SM-2 is now our own facade
  (`CARE-Semantic-Model-Version-2/implementation/Beacon2/`) built on top of
  [Severance](https://github.com/FAIR-Data-Systems/Severance), the secure SPARQL relay, and is
  scanned in that project's own `Security/` pipeline.
- The vulnerability triage docs (`VULNERABILITY_TRIAGE.md`, `build_register.py`) drop the retired
  `gdb` (GraphDB) and `beacon` images, and a "Retired images" section records why.

## [3.1.0] - 2026-09-09

### Added

- **MongoDB authentication is now enabled by default in Sextans Sight.** `install-sextans-sight.sh`
  generates a random Mongo root password (same convention as the JWT signing secret -- no new
  prompt) and wires it into both Mongo's own `MONGO_INITDB_ROOT_USERNAME`/`_PASSWORD` and FDP's
  new `mongo-auth` Spring profile (built from `markwilkinson/FAIRDataPoint`'s
  `feature/virtuoso-repository` branch, same as `fdpserv2`'s existing Virtuoso patch). Verified
  live end-to-end: a real install's admin login returns a valid JWT through the newly
  authenticated connection, with no change to any other part of the install flow.

## [3.0.0] - 2026-09-09

Sextans Sight moves off GraphDB to Virtuoso, matching Sextans Fix's own move in 2.0.0. GraphDB
is now retired from the entire suite.

### Changed (breaking)

- **Sextans Sight's triple store is now Virtuoso, not GraphDB.** Same reasoning as Fix's earlier
  move: GraphDB couldn't be made to run as a non-root user, Virtuoso is actively maintained,
  vendor-backed, and has real authentication. The bootstrap-phase `graph-db-repo-manager` is gone
  entirely (Virtuoso needs neither a repository-creation step nor a password-change REST call --
  its DBA password is set directly via the container's own `DBA_PASSWORD` environment variable).
  **Existing GraphDB-backed Sight installations have no automated path to preserve their
  (typically hand-entered) FDP metadata across this change yet** -- a fresh install is required,
  and anyone with real production metadata should hold off upgrading until a proper
  dump-and-reload migration path exists (tracked as a follow-up, not yet built).
- **FAIR Data Point itself required a real code patch** to support Virtuoso as a repository type
  (RDF4J has no built-in Virtuoso adapter). Built and verified against `markwilkinson/
  FAIRDataPoint`'s `feature/virtuoso-repository` branch (not yet merged upstream -- `fdpserv2` is
  built from that branch directly until the PR is accepted, at which point it moves back to
  tracking an official vendor release). Two real Virtuoso incompatibilities needed working
  around: RDF4J's `SPARQLRepository` has no Digest-auth support (Virtuoso rejects Basic auth
  outright), and RDF4J's `SPARQLConnection` appends a trailing `; ` to every SPARQL Update that
  Virtuoso's stricter compiler rejects. Live-verified, including the specific SPARQL construct
  FDP's own metadata-delete path uses (`RepositoryConnection#remove(null, null, null, context)`)
  -- confirmed working correctly, independent of `RepositoryConnection#size(context)`, which
  turned out to be an unreliable signal against this Virtuoso setup.
- `care`/`cdeb` images were already renamed to `care2`/`cdeb2` in 2.1.0 for the same reason;
  `fdpserv` is now `fdpserv2` -- its build source fundamentally changed (vendor image ->
  our own patched fork), and a same-named image whose source silently changed underneath it
  would be a worse record than a clean break in the tag history.

### Added

- Per-container CPU/memory limits (`mem_limit`/`cpus`) across all of Sight's services, matching
  Fix's own resource-limit pass earlier in this release line -- no service in either stack had
  a resource ceiling before that.
- Anonymous SPARQL reads are locked down on Sight's Virtuoso instance too (same `initdb.d`
  mechanism as Fix), closing the raw triple-store's direct SPARQL endpoint as an unnecessary
  attack surface -- FDP's own REST API remains the intended public-read interface, with its own
  access model.

## [2.1.0] - 2026-09-09

### Added

- **Custom datatypes in Sextans Fix.** You can now bring your own CSV and your own YARRRML
  mapping for data that doesn't fit any CARE-SM-2 model -- drop both into `Sextans-Fix/data/custom/`
  (matching basenames: `<name>.csv` + `<name>_yarrrml.yaml`) and every transformation picks them
  up automatically, entirely independent of the CARE-SM-2 Toolkit pipeline. See
  `Fix-install/README.md` for the exact convention.
- **The CARE-SM-2 auto-update is now smoke-tested before use.** Every transformation still pulls
  the latest CARE-SM-2 mapping automatically (unchanged), but a freshly-pulled mapping is now
  validated against a small known-good fixture before it's trusted -- if that check ever fails
  (a broken or corrupted upstream pull), the previous, already-verified mapping keeps being used
  instead, with a warning logged, rather than silently running unverified content against real
  data.

### Fixed

- **Sextans Fix now replaces data on each transformation instead of accumulating it forever.**
  The original GraphDB-backed pipeline replaced its entire repository's contents on every run;
  the Virtuoso migration in 2.0.0 lost that property (every record lands in its own uniquely
  generated graph, so nothing was ever actually being overwritten). Fixed: graphs under your
  configured `baseURI` are now cleared before each write, matching the original snapshot
  behavior. Custom datatypes participate in this too, if their own mapping mints graphs under the
  same `baseURI`.
- `yarrrml-rdfizer` previously operated on fixed, shared scratch paths for every transformation
  type; different jobs running around the same time (the new smoke test, a custom datatype, the
  real CARE-SM run) could have corrupted each other's output. Each type now works in its own
  scratch directory.
- Found and fixed a real bug while making the above change: a `mktemp` incompatibility with this
  image's `/bin/mktemp` (BusyBox, not GNU coreutils) was silently producing **empty transformation
  output with no visible error** in some circumstances, since the failure was never surfaced by
  the calling code. Both are now fixed -- the incompatibility, and the silent failure mode itself.

## [2.0.0] - 2026-09-09

Two breaking changes to Sextans Fix, bundled into one release: it no longer uses GraphDB, and
it no longer uses the original CARE-SM data model. Sextans Sight is unaffected by either change.

### Changed (breaking)

- **Sextans Fix's triple store is now Virtuoso, not GraphDB.** GraphDB was the one remaining
  service in the whole suite that could not be made to run as a non-root user (its own startup
  re-creates log files as root regardless of container `--user` settings), so it's been replaced
  outright rather than patched further. Virtuoso is actively maintained, vendor-backed, and has
  real authentication built in. Record data now lands in Virtuoso's single database per install
  rather than a GraphDB "repository"; the bootstrap-phase `graph-db-repo-manager` service is gone
  entirely (Virtuoso needs neither a repository-creation step nor a password-change REST call --
  its DBA password is set directly via the container's own `DBA_PASSWORD` environment variable).
  Existing GraphDB installations are not migrated automatically; a fresh install is required.
- **Sextans Fix now uses CARE-SM-2** (`wilkinsonlab/CARE-Semantic-Model-Version-2`), superseding
  the original CARE-SM model, YARRRML mapping, and Toolkit. The public CSV schema changed --
  e.g. Diagnosis's old `valueIRI` column is gone, replaced by `target`/`value`/`value_datatype`
  with real `xsd:boolean` support -- so existing CSVs written for the original CARE-SM will not
  load against the new Toolkit. See the [CARE-SM-2 migration guide](https://care-sm-semantic-model-v2.readthedocs.io/en/latest/migration.html)
  and `Fix-install/README.md`. The `care` and `cdeb` images are retired in favor of `care2` and
  `cdeb2` so the two model versions are never ambiguous in the image tag history; `care2` is now
  built from our own source rather than a collaborator's vendor image.

### Fixed

- `yarrrml-rdfizer` (`yrml`) was silently 403'ing every container-to-container request
  (`Rack::Protection::HostAuthorization`, on by default in current Sinatra/rack-protection),
  which broke the entire RDFization trigger -- the whole point of Sextans Fix. Fixed by
  neutralizing the check for this internal-only service (never exposed to a browser or the
  public internet, no host-derived logic anywhere in the app).
- `cde-box-daemon`'s Virtuoso write path (`Daemon/http_utils.rb#put_digest`) sent the full RDF
  payload on the initial, unauthenticated probe request; Virtuoso rejects that request and
  closes the connection as soon as it reads the headers, without waiting for the body, so any
  payload large enough to still be mid-transfer when the rejection arrived produced a client-side
  `ECONNRESET` instead of the expected 401 challenge. Fixed by probing with an empty body.
- `install-sextans-fix.sh`'s pre- and post-install clean-up steps threw several harmless-but-
  alarming errors on a normal run (`mkdir` on an existing directory, removing a network/container
  that doesn't exist yet, `docker rm` with no arguments when nothing matched). Also found and
  fixed a real bug in the same area: the bootstrap compose file was deleted immediately after
  bootstrapping, before the post-install clean-up step that still needed it to tear down the
  bootstrap Virtuoso container -- every install was silently leaving that container and its
  network orphaned.

### Removed

- `Fix-install/Sextans-Fix/data/CARE_yarrrml.yaml` and `CARE_yarrrml_template.yaml` -- these were
  never actually read by the running pipeline (`cde-box-daemon` fetches the mapping live from the
  CARE-SM git repo on every request and overwrites them), so keeping stale committed copies
  around was actively misleading rather than just unused.

## [1.0.0] - 2026-07-10

### Added

- `FDP_Configs/ERDERA_Base/run-erdera-configuration.sh` — wrapper script for the ERDERA FDP configuration step, so users no longer have to answer an interactive prompt that `docker compose` can't actually deliver keystrokes to.

### Fixed

- `Fix-install/install-sextans-fix.sh` and `Sight-install/install-sextans-sight.sh` now auto-detect whether the host provides the `docker compose` plugin or the standalone `docker-compose` binary, and use whichever is available.
- GraphDB bootstrap containers now bind to the port chosen during the install questionnaire (`GDB_PORT`) instead of a hardcoded `7200`, preventing a bind failure when GraphDB's default port is already in use on the host.
- `install-sextans-fix.sh` no longer leaves a stray temp compose file behind after bootstrapping (the cleanup line was a no-op string instead of an `rm` call).
- `FDP_Configs/ERDERA_Base/docker-compose.yml` now requires `FDP_PORT` via the environment instead of silently hanging on an interactive prompt.

### Removed

- Stray leftover config files from earlier manual test installs: `Sight-install/config/fdp/application-sextans1100.yml`, `Sight-install/config/fdp/application-sight2.yml`.
- Obsolete scratch note `Fix-install/change compose with or without hyphen`, superseded by the `docker compose` auto-detection fix above.

### Docker Images

- `markw/erdera-fdp-config:0.0.1` — content unchanged this release; the orchestration around it (compose file + wrapper script) was fixed to be usable non-interactively. This image is shared verbatim with the Rare2FAIR project; both repos' Docker Compose files are kept pointing at the same tag.
