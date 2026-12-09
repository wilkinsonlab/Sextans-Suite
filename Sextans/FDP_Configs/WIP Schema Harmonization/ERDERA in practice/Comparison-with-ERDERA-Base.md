# ERDERA in practice vs ERDERA Base

Compares the 116 healthy Index entries (see [README](README.md)) with the SHACL shapes in [`../ERDERA Base/`](../ERDERA%20Base/). NON-CANONICAL, like everything in this folder.

> **Update (later the same day).** I re-ran the Base through a second implementation, [tools/shacl_lite.py](tools/shacl_lite.py), which parses the real `.shacl` files instead of relying on my transcription: **104 of 104 comparable constraints give identical failure counts** ([data/base_engine_conformance.csv](data/base_engine_conformance.csv)). The same engine also fails to parse `distribution.shacl` at the `] , sh:property [` join, supporting the §7.1 concern (still my parser, not a reference one), so the Distribution-specific rows below remain hand-encoded. Still not pySHACL.

> **Original method caveat.** I did not have a SHACL engine available (`rdflib`/`pyshacl` not installed, no `pip`). The constraints in the `.shacl` files were **transcribed by hand** into [tools/compare_base.py](tools/compare_base.py) and run over the harvested graphs. It supports only what those files use (`nodeKind`, `datatype`, `minCount`, `maxCount`, `sh:in`, `sh:hasValue`, `sh:node`). Treat every count as "very likely", and re-run with `pyshacl` before quoting any. Row-level results: [data/base_conformance.csv](data/base_conformance.csv).

## 1. What ERDERA Base says

| File | Targets | What it adds |
|---|---|---|
| `resource.shacl` | **`dcat:Resource`** | the whole common core (below), plus `:OrgShape` (publisher) and `:AgentShape` (contact) |
| `catalog.shacl` | `dcat:Catalog` | `foaf:homePage` (0..1) |
| `dataset.shacl` | `dcat:Dataset` | 4 mandatory EHDS/DPV statements (`healthdcatap:healthCategory`, `dct:spatial`, `dpv:hasPersonalData`, `healthdcatap:healthTheme`, each with `sh:hasValue`) |
| `distribution.shacl` | `dcat:Distribution` | 4 mandatory: `dcat:accessURL`, `dct:format` (IRI), `dct:rights` (IRI), `dcat:byteSize` (`xsd:nonNegativeInteger`) |
| `data-service.shacl` | `dcat:DataService` | all optional: `endpointURL`, `endpointDescription` (IRI), `dct:type` (EDAM), `servesDataset` |
| `patient-registry.shacl` | `ejp:PatientRegistry` | `ejp:populationCoverage` → `sio:SIO_001166` node with `rdfs:label` ∈ {National, International, Regional, European} |
| `biobank.shacl` | `ejp:Biobank` | same `populationCoverage` shape |
| `guideline.shacl` | `ejp:Guideline` | empty |

**Inheritance, as you described:** every resource is a `dcat:Resource`, so `ResourceShape` applies to **all** classes, including FDP roots, DataServices and Distributions, on top of whatever the class shape adds. In practice this holds in the data: **116/116 entries carry `rdf:type dcat:Resource`** (the PatientRegistry carries *only* `dcat:Resource` + `ejp:PatientRegistry`, which is consistent with the "Resource subtype" pattern of `patient-registry.shacl`). The shapes are not `sh:closed`, so the many extra predicates in practice never cause a failure; only missing or wrongly-typed values do. The Index contains **no** `ejp:Biobank` or `ejp:Guideline` resources.

## 2. Headline

**Only 2 of 116 entries (both EGA: its Catalog and its FDP root) pass ERDERA Base.** They are also the only entries whose publisher has an organisation description and landing page.

| Strictness | Catalog (23) | Dataset (33) | Distribution (36) | DataService (15) | FDP (8) | Registry (1) |
|---|---:|---:|---:|---:|---:|---:|
| Full Base: `Resource` + class shape | 1 | **0** | **0** | **0** | 1 | 0 |
| `Resource` shape only | 1 | 0 | 0 | 0 | 1 | 0 |
| … ignoring the *inside* of publisher/contact nodes (they must still exist) | 3 | 7 | 0 | 0 | 2 | 1 |
| … and ignoring publisher, contact and `vpConnection` entirely | 3 | **23** | 0 | 0 | 2 | 1 |

Datasets fail the full Base because **none** of the four class-specific EHDS/DPV statements is published anywhere (0/33 each); Distributions fail it because `dct:format`/`dct:rights` are never used (0/36) and `dcat:byteSize` is mostly absent. These are "Base is ahead of practice" gaps, not bugs in the FDPs.

## 3. `ResourceShape`, predicate by predicate (applies to all 116)

| Base requirement | Entries failing | Practice |
|---|---:|---|
| `dct:title` literal 1..1 | 0 | ✓ universal |
| `dct:description` literal 1..1 | 24 | Distribution ×17, Catalog ×4, DataService, Dataset, FDP (two descriptions) |
| `dcat:landingPage` IRI ≤1 | 0 | ✓ (42 use it) |
| `ejp:vpConnection` IRI, **only** `VPDiscoverable`, ≤1 | 15 | 115/116 publish it. The 15 failures all carry an **extra** `VPContentDiscovery` (Catalog ×3, Dataset ×8, Distribution ×2, DataService, FDP). Base's `sh:in` and `maxCount 1` forbid it. |
| `dcat:theme` IRI ≥1 | **70** | Distribution 34/36, DataService 14/15, Catalog 18/23 lack it. 12 of the 18 Catalogs *do* have `dcat:themeTaxonomy` (not in Base) |
| `dcat:keyword` literal ≥1 | **86** | Distribution 35/36, DataService 15/15, Catalog 20/23, Dataset 10/33, FDP 6/8 lack it. 16 of these (Dataset 8, Catalog 4, FDP 3, Distribution 1) *do* have `dct:keyword`, which Base ignores |
| `foaf:logo` IRI ≤1 | 0 | ✓ |
| `dcat:version` literal ≤1 | 0 | ✓ (but 12 use it; **93 use `dct:hasVersion`**, which Base does not mention) |
| `dct:identifier` literal ≤1 | 16 | 13 DataServices + 3 legacy Catalogs publish an **IRI** instead of a literal (the legacy generator) |
| `dct:language` IRI 1..1 | 6 | all 6 are WikiPathways (Catalog, Dataset, 4 Distributions); IRI spelling varies elsewhere but Base doesn't constrain it |
| `dct:license` IRI 1..1 | 6 | the same 6 WikiPathways resources. Base's hint is the `w3id.org/ejp-rd/resources/licenses/v1.0/` collection; only **1** entry (a SIMPATHIC Catalog) uses it, the rest use rdflicense/Creative Commons |
| `dct:accessRights` IRI ≤1 | 0 | ✓ (106 use it, as an in-graph `dct:RightsStatement`) |
| `dct:publisher` → `OrgShape` (name, **description**, **landingPage**; logo optional), 1..1 | **114** | 110 have a publisher; **only EGA** gives it a description and landing page. Most are typed `foaf:Agent`, not `foaf:Organization` |
| `dcat:contactPoint` → `AgentShape` (`vcard:url`), 1..1 | **85** | missing on 76 entries (Distribution 30/36, Catalog 15/23, DataService 15/15, Dataset 14/33, FDP 2/8); 9 more have a contact without `vcard:url` (`vcard:Organization`+`vcard:fn` style) |
| `odrl:hasPolicy` IRI ≤1 | 0 | used once (FDPP test data) |
| `dct:issued` / `dct:modified` `xsd:dateTime` ≤1 | 1 / 1 | the ePROVIDE Distribution has two `dct:issued` (a `dateTime` *and* an `xsd:date`) |

The biggest mismatches are the ones the Base marks mandatory with the comment "new section": **publisher-as-Organization-with-description-and-landing-page** and **contactPoint**, plus the `Resource`-level `keyword`/`theme`, which Distributions and DataServices almost never carry.

## 4. Class shapes vs practice

- **Catalog:** `foaf:homePage`: ✓. 8 Catalogs publish it, all conform. (Whether FOAF's own term is `homePage` or `homepage` is a separate question; the Base and 8 Catalogs agree on `homePage`, ePROVIDE's organisation node uses `homepage`.)
- **Dataset:** `healthdcatap:healthCategory`, `dct:spatial`, `dpv:hasPersonalData`, `healthdcatap:healthTheme`: **0/33 each**. The nearest thing in practice is `ejp:personalData "true"/"false"` (a plain literal, 8 Datasets plus 2 on the legacy namespace), which says something related but is a different predicate and datatype.
- **Distribution:** `dcat:accessURL` ≥1: 24/36 pass. `dct:format` (IRI) and `dct:rights` (IRI): 0/36; practice uses **`dcat:mediaType`** (33, plain literal) and `dct:license`. `dcat:byteSize`: 5/36 present, **all 5 are plain literals**, so fail `xsd:nonNegativeInteger`.
- **DataService:** `endpointURL` ✓ (21); `endpointDescription`: 1 literal (Metabolights) fails the IRI requirement, 1 IRI (Beacon) passes; `dct:type` ✓ but the single value is `ejp:VPBeacon2_catalog`, not an EDAM term; `servesDataset` ✓.
- **PatientRegistry:** `ejp:populationCoverage`: ✓ the one entry conforms (labels European / International / National).
- **FDP root:** no class shape in the Base. Roots are governed only by `ResourceShape`, so their FDP-specific predicates (`fdpo:metadataCatalog`, `fdpo:fdpSoftwareVersion`, …) are unconstrained.

## 5. Published but absent from Base

All permitted (the shapes are open), but they are what any harmonised schema will have to decide about. Entries using each, of 116:

| Predicate | n | Where it comes from |
|---|---:|---|
| `fdpo:metadataIssued` / `Modified` | 111 | FDP software |
| `dct:hasPart` | 109 | FDP software |
| `rdfs:label` | 107 | FDP software |
| `fdpo:metadataIdentifier` (+ `datacite:Identifier` node) | 107 | FDP software; overlaps Base's `dct:identifier` literal |
| `dct:conformsTo` | 106 | FDP software / profile link. **Commented out in `resource.shacl`** |
| `dct:isPartOf` | 100 | FDP software |
| `sio:SIO_000628` (FAIR metrics) | 99 | FDP software (live FDPs only) |
| `dct:hasVersion` | 93 | competes with Base's `dcat:version` (12) |
| `dcat:mediaType` | 33 | competes with Base's `dct:format` (IRI) for Distributions |
| `dct:keyword` | 22 | competes with Base's `dcat:keyword` (30) |
| `dcat:distribution` / `dcat:dataset` / `dcat:service` / `dcat:accessService` | 22 / 17 / 5 / 19 | structural links (containment) |
| `ejp:personalData` | 19 (+4 legacy namespace) | EJP-RD practice; related to Base's `dpv:hasPersonalData` |
| `dcat:downloadURL` | 16 | Base's "Access URL (the URL for a direct download)" label describes `downloadURL`'s DCAT meaning, but its path is `accessURL` |
| legacy `purl.org/ejp-rd/…` and `rdf.biosemantics.org/…fdp-o#` | 16 | old generators; duplicates of modern triples |
| `dct:creator` | 16 | EJPRD legacy |
| `dcat:themeTaxonomy` | 14 | Catalogs; competes with Base's `dcat:theme` |
| `fdpo:metadataCatalog`, `re3data:repositoryIdentifier`, `fdpo:fdpSoftwareVersion` | 7 / 6 / 6 | FDP roots only |

Base paths **never** used by any entry: `healthdcatap:healthCategory`, `healthdcatap:healthTheme`, `dct:spatial`, `dpv:hasPersonalData`, `dct:format`, `dct:rights`.

## 6. Where Base has already decided a choice that practice splits

| Concept | Base chooses | Practice | If practice moved to Base |
|---|---|---|---|
| keyword | `dcat:keyword` | `dcat:keyword` 30 · `dct:keyword` 22 (6 entries use both, identical values) | 16 of the 86 failures go away by accepting either; 70 entries have *no* keyword at all |
| version | `dcat:version` (plain literal) | `dct:hasVersion` 93 · `dcat:version` 12 (3 use both; 2 float-typed) | the largest rename (≈93 entries); not a failure today because Base doesn't require a version |
| theme | `dcat:theme` | Catalogs mostly `dcat:themeTaxonomy` (14) | 12 Catalog failures go away |
| identifier | `dct:identifier` literal ≤1 | FDP's `fdpo:metadataIdentifier` node (107) vs legacy `dct:identifier` IRI (16) | only the 16 legacy IRIs actually *fail*; the 107 are extra |
| contact | `vcard:Agent` + `vcard:url` | ✓ in live FDPs; `vcard:Organization`+`vcard:fn` in hand-authored | (also settles my earlier question: `vcard:Agent` is the Base's own class, so it is by design) |
| publisher | Organisation + description + landing page | `foaf:Agent`+name (majority) | this is the largest content gap (114 entries) |
| distribution reach | `accessURL` + `format` IRI + `rights` IRI + `byteSize` | `accessURL`/`downloadURL` + `mediaType` literal | structural change, not a rename |

## 7. Observations about the Base files themselves

1. **`distribution.shacl` looks syntactically broken.** It joins its property shapes as `] , sh:property [` (3 times). In Turtle the comma continues an object list, so `sh:property` would be read as an *object*, and the next `[` is then a parse error. I could not confirm with a parser; please run it through one. If it does fail to load, Distributions are effectively **ungoverned** today.
2. **`vpConnection` is narrower than practice:** `sh:in (VPDiscoverable)` + `maxCount 1`, yet 15 entries also publish `VPContentDiscovery`. Either the Base should permit a second value or those entries are non-conformant. (A `sh:targetClass ejp:VPConnection` sits inside that property shape; it has no effect there.)
3. **`conformsTo` is commented out**, yet 106/116 entries publish it (it is how a consumer finds the profile).
4. **`sh:hasValue` constraints contradict their own help text.** `dct:spatial` says "Europe …/EU **or** Germany …/DE", but `sh:hasValue <…/EU>` requires the EU value specifically; likewise `healthCategory` ("or more specific categories") and `healthTheme`. A national registry that uses only `…/DE` would fail. The intent looks like `sh:in`/"at least one of", not `hasValue`.
5. **Distribution semantics:** the label "Access URL (the URL for a direct download)" is DCAT's `downloadURL`, not `accessURL`; `byteSize` is *mandatory* for every Distribution, including REST-API and HTML-page Distributions where a download size is not meaningful.
6. **`:AnnotationShape` is defined twice** (identical, in `biobank.shacl` and `patient-registry.shacl`); fine if loaded together, redundant otherwise. `guideline.shacl` is an empty shape.
7. **Inheritance side effects.** Because every class is a Resource, `dcat:theme` ≥1, `dcat:keyword` ≥1 and a contact point become mandatory for **Distributions, DataServices and FDP roots**, and they are the main reasons those classes do not pass. Whether that is intended is a design question.
8. **Typing:** `OrgShape`/`AgentShape` target `foaf:Organization`/`vcard:Agent` but nothing requires the publisher/contact value to *have* that class (no `sh:class`). Under a literal `sh:node` reading, a `foaf:Agent`-typed publisher is still checked (as I did); under a `sh:targetClass`-only reading it would not be checked at all, and most of the 114 failures would vanish (only publishers typed `foaf:Organization` would still be checked). Worth deciding which is meant.

## 8. Preliminary read for harmonization

- **Practice should follow Base (Base already decided):** `dcat:keyword`, `dcat:theme` for Catalogs, `dct:identifier` as a literal, `xsd:dateTime` on `dct:issued/modified`. Cheap, mostly additive (add the Base predicate alongside).
- **Base should probably follow practice:** allow `VPContentDiscovery` (or a list) in `vpConnection`; restore `dct:conformsTo`; let `hasValue` constraints accept alternatives; decide on `mediaType` vs `dct:format`; reconsider mandatory `byteSize`.
- **Silent in Base but near-universal in practice:** the FDP-software predicates (`fdpo:metadata*`, `dct:hasPart/isPartOf`, `rdfs:label`, `conformsTo`, FAIR-metrics links). These probably need to be *named* (as an FDP profile layer) rather than left implicit.
- **Biggest content gap:** publisher as an Organisation and a contact point (114 and 85 entries respectively).
- **Next step I would suggest:** run the Base through a real parser and `pyshacl` against [data/index-snapshot.json.gz](data/index-snapshot.json.gz) to turn these estimates into exact figures.
