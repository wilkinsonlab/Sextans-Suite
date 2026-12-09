# ERDERA in practice: schemas actually used by healthy FDPs

> NON-CANONICAL exploration (see the parent README). Observations of what is *published*, not of what is *correct*.

**Snapshot:** 2026-11-30, from the [ERDERA Lean FDP Index](https://erdera-vp-index.linkeddata.systems/) public SPARQL endpoint.

## What was surveyed

| | |
|---|---|
| Entries in the Index | 122 |
| "Active and healthy" (status `accepted`, 0 consecutive failures, **no warnings**) | **116**, all analysed here |
| Excluded | 6 `DataService` entries flagged `accepted_with_warning` because their endpoint host is dead (4 × `ejp-rd-dev1.vm.cesnet.cz`/`ejprd.fair-dtls.surf-hosted.nl` NXDOMAIN, 1 × HTTP 404, 1 × `www448.lamp.le.ac.uk` NXDOMAIN). Their *metadata* is still harvested; they are only excluded because they are not "healthy". |

All 116 were last checked 2026-11-30 with 0 failures, so the filter is really the warnings flag.

### Classes, as I split them

| Class | n | How assigned |
|---|---|---|
| [Catalog](Catalog.md) | 23 | Index type `Catalog` |
| [Dataset](Dataset.md) | 33 | Index type `Dataset` |
| [Distribution](Distribution.md) | 36 | Index type `Distribution` |
| [DataService](DataService.md) | 15 | Index type `DataService`, **minus** the FDP roots below |
| [FAIRDataPoint](FAIRDataPoint.md) | 8 | typed `fdp-o:FAIRDataPoint` / `fdp-o:FairDataPoint` (the Index files 6 of these under `DataService`, 2 under `FAIRDataPoint`) |
| [PatientRegistry](PatientRegistry.md) | 1 | typed `ejprd:PatientRegistry` |
| [Helper nodes](HelperNodes.md) | n/a | Agent, Identifier, RightsStatement, LDP containers, metrics nodes: not registered entries but part of every graph |

### Source "families" (grouped by host; used throughout the tables)

| Family | Host | Entries | What it is |
|---|---|---:|---|
| **EJPRD-wp13** | `w3id.org/ejp-rd/fairdatapoints/wp13` (Leiden) | 84 (72%) | EJP-RD WP13 incubator FDP: a live FDP-reference-implementation instance, many contributors |
| SIMPATHIC | `w3id.org/simpathic/fdp` | 7 | live FDP |
| WikiPathways | `fdp.wikipathways.org` | 7 | **static** Turtle documents, hand/script-generated |
| EATRIS | `fdp.eatris.eu` | 6 | live FDP |
| EURO-NMD | `euro-nmd.codeberg.page` | 5 | **static** Turtle (copied from a live FDP at Freiburg) |
| ePROVIDE | `erdera.github.io/WP13.3_document_based_fdp` | 4 | **static** "document-based FDP", uses LDP containers |
| EGA | `ejp-rd-fdp.ega-archive.org` | 2 | live FDP |
| ciroco | `fair.ciroco.org` | 1 | live FDP (FDP root only) |

**Bias warning:** because EJPRD-wp13 is ~72% of the sample, "the norm" below largely means "what EJPRD-wp13 does". The interesting signal is almost always in the other 28%.

## The headline: the schemas are *very* consistent at the core

Every healthy entry carries `rdf:type dcat:Resource` plus its DCAT class and a `dct:title`; every entry except the single PatientRegistry also carries `ejprd:vpConnection` (the VP discoverability flag). In the five FDP-reference-implementation families the entire "FDP default" profile shape is reproduced almost verbatim: `fdpo:metadataIssued/Modified`, `dct:conformsTo` → a host-local `…/profile/<uuid>`, `dct:accessRights` → a `#accessRights` `dct:RightsStatement` node, `fdpo:metadataIdentifier` → a `#identifier` `datacite:Identifier` node, `dct:hasPart`, `dct:isPartOf`, `dct:license`, `dct:language`, `dct:publisher`. The profile UUIDs are **identical across hosts** (only the host prefix differs), confirming they are all running the same default SHACL profiles:

| Class | Profile UUID (label from the data) | Used by |
|---|---|---|
| Catalog | `a0949e72-…` ("Catalog Profile") | 21 of 23 (EJPRD, SIMPATHIC, EATRIS, EGA, EURO-NMD) |
| Dataset | `2f08228e-…` ("Dataset Profile") | 31 of 33 |
| Distribution | `02c649de-…` ("Distribution Profile") | 30 of 36 |
| FAIR Data Point | `77aaad6a-…` ("FAIR Data Point Profile") | 6 of 8 |
| DataService | `55a581ed-…` ("Dataservice Profile") ×14, `6b95ab95-…` ("DataService2 Profile") ×1 | 15 of 15 |
| PatientRegistry | `e189ece9-…` ("PatientRegistry Profile") | 1 of 1 (custom to EJPRD-wp13) |

## Cross-cutting differences (details are in the per-class files)

Ranked by how much they would matter for harmonization.

1. **Competing predicates for the same idea** (the main finding).
   | Concept | Variant A | Variant B | Notes |
   |---|---|---|---|
   | version | `dct:hasVersion` (Catalog 16, Dataset 26, Distribution 30, DataService 15, FDP 5, PatientRegistry 1) | `dcat:version` (Catalog 2, Dataset 6, Distribution 1, FDP 3) | EATRIS uses `dcat:version` almost exclusively; a handful use both |
   | keyword | `dcat:keyword` (Dataset 23) | `dct:keyword` (Dataset 12) | 4 Datasets + 1 Catalog + the PatientRegistry use both |
   | theme (Catalog) | `dcat:themeTaxonomy` (14) | `dcat:theme` (5) | EATRIS emits both with the same values |
   | VP flag | `https://w3id.org/ejp-rd/vocabulary#vpConnection` | legacy `http://purl.org/ejp-rd/vocabulary/vpConnection` | the legacy namespace appears **in addition to** the new one on 13 Datasets + 3 Distributions (all EJPRD-wp13); same for `personalData` |
   | issued/modified (service-type) | `fdpo:` (`https://w3id.org/fdp/fdp-o#`) | legacy `http://rdf.biosemantics.org/ontologies/fdp-o#` | 3 Catalogs + 13 DataServices carry the legacy pair *alongside* the modern pair |
   | resource dates | `fdpo:metadataIssued/Modified` (always) | `dct:issued/modified` (optional) | `dct:` dates come in 4 forms: microsecond `Z`, whole-second `Z`, `….fff` with **no timezone** (13 legacy DataServices), and plain `xsd:date` (one ePROVIDE Distribution) |
2. **Object *shape* varies even when the predicate agrees.** `dct:publisher` and `dcat:contactPoint` are a blank node, a local IRI node, an external IRI (ORCID), or a *literal string* depending on the family and the node types differ (`foaf:Agent`, `foaf:Organization`, `foaf:Agent`+`foaf:Organization`, `vcard:Agent`, `vcard:Organization`). See [HelperNodes.md](HelperNodes.md).
3. **Type vocabulary slips:** `fdp-o:FairDataPoint` (WikiPathways) vs `fdp-o:FAIRDataPoint` (everyone else); `dcat:dataService` (lower-case *d*, used as an `rdf:type`) on 13 helper nodes in EJPRD-wp13 DataServices; `foaf:Organisation` (UK spelling) in the FDPP test data; `foaf:homePage` (8 Catalogs) vs `foaf:homepage` (ePROVIDE, on its Organization nodes).
4. **Static / "document-based" FDPs are systematically thinner** than live-FDP output (WikiPathways, ePROVIDE, partly EURO-NMD): missing `conformsTo`, `accessRights`, identifiers, publisher, licence, language, and so on. WikiPathways Distributions carry little more than a title and a download URL. Whether that is a bug or a deliberate "lean" choice is a harmonization question.
5. **Value hygiene**, not schema but it will bite any validator: language IRIs in 4 spellings (`http://id.loc.gov/vocabulary/iso639-1/en`, `https://…/en`, `https://…/en.html`, `…/iso639-2/eng`); licence IRIs with/without trailing slash and a mixture of rdflicense.appspot.com, creativecommons.org, SPDX and ad-hoc URLs; `dcat:mediaType` as a plain literal everywhere (never an IANA IRI); theme IRIs from OBO PURLs *and* `identifiers.org` *and* BioPortal PURLs for the same ontologies.
6. **Test data is live in the Index:** the three `FDPP test …` resources carry `example.org` values for licence, accessRights, conformsTo, themes and an ODRL policy.

## Caveats

- This is the **Index's harvested view**, not raw FDP output. The Index adds `rdfs:isDefinedBy` to every graph (absent from, e.g., EATRIS's raw Turtle), so I ignore that predicate. Everything else I checked against raw output matched, but I could only compare raw for EATRIS and EURO-NMD: the Leiden host (`wp13.fdps.ejprd.semlab-leiden.nl`, behind `w3id.org`) serves a self-signed certificate and I did not bypass verification. EJPRD-wp13 conclusions therefore rest on the Index copy.
- Counts are *entries using a predicate at least once* (not triple counts). Per-predicate/per-family numbers for every class are in [data/predicate_matrix.csv](data/predicate_matrix.csv).
- Only the *primary* resource of each graph is profiled for the class tables. Bundled sibling resources (WikiPathways bundles its whole tree into `index.ttl`) are profiled via their own registered entries.
- The FOAF term being `homepage` (lower-case) was from my recollection; HealthRI's shapes also use `foaf:homepage`, which supports it. (`vcard:Agent` is the class ERDERA Base itself uses for contacts, so it is by design.)

## Comparison with HealthRI (the migration target)

[Comparison-with-HealthRI.md](Comparison-with-HealthRI.md) validates the entries against Health-RI's FDP SHACL bundles (`../HealthRI/FairDataPointShape/`, copied from `Health-RI/health-ri-metadata` `develop` @ `18a18817`). Headline: **0 of the 107 Catalog/Dataset/Distribution/DataService entries conform** (HealthRI defines no FDP-root schema; our data still types 6 of 8 roots `dcat:DataService`, which should be dropped). Closest: Distributions (typically 1 to 2 failing requirements, mostly `mediaType` as an IRI) and Catalogs (2). Furthest: DataServices (7) and Datasets (6). Many gaps are mechanical (IRIs, datatypes, timezone suffix, identifier literals, one legislation constant); the real blockers are **publisher** (identifier/homepage/mbox) and **contact** (email) nodes, needed on every class. There are 33 distinct publisher labels and 19 distinct contacts, so this is per-organisation work, not per-record.

## Comparison with ERDERA Base

[Comparison-with-ERDERA-Base.md](Comparison-with-ERDERA-Base.md) checks all of the above against the SHACL shapes in `../ERDERA Base/` (which, via `dcat:Resource` inheritance, apply to every class). Headline: **only 2 of 116 entries (both EGA) pass**; the Base is ahead of practice on EHDS/DPV statements and on organisation-style publishers, and narrower than practice on `vpConnection`. The checker is hand-encoded, not a SHACL engine: see the caveat in that file.

## Files

- Per class: [Catalog](Catalog.md) · [Dataset](Dataset.md) · [Distribution](Distribution.md) · [DataService](DataService.md) · [FAIRDataPoint](FAIRDataPoint.md) · [PatientRegistry](PatientRegistry.md) · [Helper nodes](HelperNodes.md)
- **[data/FDP_gap_register.xlsx](data/FDP_gap_register.xlsx): the strategy workbook** (123 distinct issues x entries affected, fix kind, per-entry tracker, workload by class/family). Built by `python3 -I tools/build_workbook.py`; its 932 formula cells were checked against an independent LibreOffice recalculation (0 differences). Not opened in Excel itself.
- [Comparison with HealthRI](Comparison-with-HealthRI.md) · [Comparison with ERDERA Base](Comparison-with-ERDERA-Base.md)
- [data/healthri_engine_conformance.csv](data/healthri_engine_conformance.csv), [data/healthri_engine_entries.csv](data/healthri_engine_entries.csv): class × HealthRI requirement, and per-entry failing requirements (`base_engine_*.csv` = the same for ERDERA Base)
- [data/predicate_matrix.csv](data/predicate_matrix.csv): class × predicate × family counts
- [data/base_conformance.csv](data/base_conformance.csv): class × ERDERA-Base constraint → how many entries fail, and how
- [data/entries_healthy.csv](data/entries_healthy.csv): the 116 entries analysed
- [data/index-snapshot.json.gz](data/index-snapshot.json.gz): every triple used (so this can be re-analysed without the live Index)
- [tools/survey.py](tools/survey.py): regenerates the snapshot and CSVs (`python3 tools/survey.py data`; stdlib only)
- [tools/compare_base.py](tools/compare_base.py): the earlier hand-encoded Base checker (`base_conformance.csv`)
- [tools/shacl_lite.py](tools/shacl_lite.py) + [tools/compare_shapes.py](tools/compare_shapes.py): a small SHACL-subset engine that parses the real shape files; `python3 -I tools/compare_shapes.py healthri data` (or `base`). Not pySHACL; see the method note in each comparison
