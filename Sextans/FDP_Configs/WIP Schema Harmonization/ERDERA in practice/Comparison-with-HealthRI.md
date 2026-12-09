# ERDERA in practice vs the HealthRI FDP shapes (the migration target)

NON-CANONICAL, like everything in this folder. Compares the 116 healthy Index entries (see [README](README.md)) with Health-RI's FDP SHACL bundles, copied into [`../HealthRI/FairDataPointShape/`](../HealthRI/FairDataPointShape/) (provenance in `SOURCE.txt`: `Health-RI/health-ri-metadata`, branch `develop`, commit `18a18817`, 2026-11-20; their README says these target FDP Reference Implementation 1.16 and "Compatibility with the FDP version being used requires separate verification").

> **Method.** No SHACL engine could be installed (a PyPI download was denied, and `pip` is absent), so I wrote a small engine, [tools/shacl_lite.py](tools/shacl_lite.py), that **parses the actual `.ttl` files** and validates the harvested graphs. It supports exactly the constructs these shapes use (`nodeKind`, `datatype`, `minCount`, `maxCount`, `pattern`, `uniqueLang`, `in`, `sh:node`) and raises an error on anything else, so nothing is silently skipped. HealthRI's shapes use only those constructs. Check of the engine: run on the ERDERA Base shapes, it reproduces my earlier hand-encoded numbers **exactly (104/104 constraints)**. Still not pySHACL: re-run with it when possible. Row-level output: [data/healthri_engine_conformance.csv](data/healthri_engine_conformance.csv), per entry [data/healthri_engine_entries.csv](data/healthri_engine_entries.csv). Re-generate: `python3 -I tools/compare_shapes.py healthri data`.

## 1. Headline: how far away are we?

**0 of the 107 Catalog, Dataset, Distribution and DataService entries conform. Every one fails at least one mandatory requirement.** HealthRI defines **no schema for an FDP root** (see §1a), so the 8 roots and the PatientRegistry are outside this count. (The engine also reports 6 roots as "governed", only because our data still types them `dcat:DataService`; that is an artefact of our data, not a HealthRI requirement.)

| Class | Entries | Failing HealthRI requirements per entry (min / median / max) | The gap in one line |
|---|---:|---|---|
| Distribution | 36 | 1 / 1.5 / 3 | `dcat:mediaType` must be an **IRI** (33 are literals); `accessURL` missing on 12 |
| Catalog | 23 | 2 / 2 / 3 | publisher detail (identifier, homepage, mbox) and a contact **email**; 4 lack a description |
| Dataset | 33 | 6 / 6 / 9 | no creator, applicable legislation, access-rights value, contact email, publisher detail, identifier literal |
| DataService | 15 | 4 / 7 / 7 | no contact email, `endpointDescription`, theme; IRI identifiers; publisher detail |
| FDP roots that our data types `dcat:DataService` (EJPRD-wp13, SIMPATHIC, EATRIS, EGA, ciroco, WikiPathways) | 6 | avg 4.7 | *artefact*: they fail the DataService shape only because of the extra type (see §1a) |
| FDP roots not typed `dcat:DataService` (EURO-NMD, ePROVIDE) | 2 | not governed | HealthRI has no FDP-root shape |
| PatientRegistry (ERKReg) | 1 | not governed | no HealthRI shape |

So the target is **closest for Distributions and Catalogs, furthest for Datasets and services**. By family (average failing requirements per governed entry, HealthRI vs Base for the same entries): EGA 3.0 (Base 0.0), EURO-NMD 3.0 (4.5), ePROVIDE 3.3 (4.0), SIMPATHIC 3.6 (3.6), EJPRD-wp13 3.9 (4.9), WikiPathways 4.0 (6.9), ciroco 5.0 (4.0), EATRIS 5.7 (5.8). (Not a like-for-like score: the two targets have different numbers of mandatory items, and the Base's Distribution shape cannot be loaded, which flatters Base for Distributions.) EGA is the one family that follows the Base closely and is not close to HealthRI.

## 1a. Does HealthRI type FDPs as DataServices? No, and it has no FDP-root schema at all

HealthRI's `Properties.yaml` (v2.1.0) lists exactly seven schemas to publish: **Resource, Dataset, Catalog, Distribution, Dataset Series, Data Service, Table Group**. There is no FAIR-Data-Point / root / `fdp-o` schema anywhere in the repository (I searched the repo's `.md`/`.yaml`/`.ttl`/`.json` files, other than the `ReusedCommunityStandards`, `ValueLists` and `PiecesShape/hrishapes-*` files, for `fdp-o`, `FAIRDataPoint`, `MetadataService`, `FDP`. 40 of 49 fetched; 9 timed out (root and `Formalisation` READMEs, four example-data `.ttl` files incl. the catalog/dataset/distribution examples, `PiecesShape/README.md`, `Modules/Imaging/README.md`, `tests/testdata/README.md`). The hits in the 40 are all about the FDP *software* and publishing pipeline, none about a root class; the DataService example I read separately). Their `DataService` is an ordinary DCAT service: in the resource tree it is a **child of a Distribution** via `dcat:accessService` (`resources: Data Service: parentResource: Distribution`), and the shipped example is a plain `a dcat:DataService` WMS endpoint. The FDP root is simply outside their model.

Consequences for us:
- Practice also has the *right* pattern on 6 Distributions (`dcat:accessService` → a registered DataService, same as HealthRI), but the **wrong** one on the 13 legacy DataServices, which carry `dcat:accessService` on the service itself.
- **6 of our 8 FDP roots still carry `rdf:type dcat:DataService`** (alongside `fdp-o:FAIRDataPoint` and `fdp-o:MetadataService`): EJPRD-wp13, SIMPATHIC, EATRIS, EGA, ciroco, WikiPathways. (My recollection is that FDP-O makes `fdp-o:MetadataService` a subclass of `dcat:DataService`, which would be why FDP software emits it; unverified.) Because the HealthRI `DataService` shape targets `dcat:DataService`, those roots would be validated as if they were real services, which is exactly the confusion you describe. The Index's own `type` field has the same problem (it files these 6 under `DataService`).
- **Gap to close on our side:** drop `dcat:DataService` from FDP roots (keep `fdp-o:FAIRDataPoint`). That removes the 6 roots from the DataService shape and leaves them, correctly, ungoverned by HealthRI.

## 2. What HealthRI requires, and where practice stands

Mandatory (`minCount ≥ 1`) top-level requirements, with how many entries of each class **fail**:

| Class | Requirement | Fail | What practice has instead |
|---|---|---:|---|
| **Catalog** (23) | `dcat:contactPoint` → `vcard:Kind` with `vcard:hasEmail` (`mailto:`) | 23 | 8 have a contact, **none has an email** (`vcard:url`); 15 have none |
| | `dct:publisher` → `foaf:Agent` with `dct:identifier`, `foaf:homepage`, `foaf:mbox`, `foaf:name` | 23 | 22 have a publisher node, 21 of them with a name (EATRIS's is a literal string); **none has identifier or mbox**; `foaf:homepage` only on ePROVIDE's |
| | `dct:description` | 4 | present on 19 |
| | `dct:title` | 0 | ✓ |
| **Dataset** (33) | `dcat:contactPoint` (with email) | 33 | 19 have a contact, none with email; 14 none |
| | `dcatap:applicableLegislation` ≥1 | 33 | not published anywhere |
| | `dct:creator` ≥1 (Agent shape) | 33 | not published |
| | `dct:accessRights` ∈ {EU authority `PUBLIC`, `RESTRICTED`, `NON_PUBLIC`} | 33 | 29 point to an in-graph `dct:RightsStatement` node (24 say "no access restriction", 5 "Contact the owner/curator…"), 2 to external IRIs (EATRIS disclaimer page, the `example.org` test), 2 have none |
| | `dct:publisher` (Agent with identifier/homepage/mbox/name) | 33 | name only |
| | `dct:identifier` literal 1..1 | 31 | 2 have it; others use `fdpo:metadataIdentifier` node |
| | `dcat:keyword` ≥1 | 10 | 23 pass; 8 of the 10 have `dct:keyword` instead |
| | `dct:description`, `dcat:theme` | 1 each | ✓ otherwise (WikiPathways) |
| | `dct:title` | 0 | ✓ |
| **Distribution** (36) | `dcat:accessURL` 1..1 | 12 | 8 of these have a `downloadURL` instead |
| | `dct:license` 1..1 | 4 | the 4 WikiPathways Distributions |
| | `dct:title` | 0 | ✓ |
| | *(optional but failing)* `dcat:mediaType` must be an **IRI** | 33 | all plain literals |
| | *(optional but failing)* `dcat:byteSize` `xsd:nonNegativeInteger` | 5 | plain literals |
| | *(optional but failing)* `dct:issued`/`modified` | 1 | the ePROVIDE Distribution (`xsd:date` + a duplicate) |
| **DataService** (15) (+6 roots, artefact) | `dcat:contactPoint` (with email) | 15 (+6) | none has an email |
| | `dcat:endpointDescription` (IRI) | 14 + 6 | 1 literal, 1 IRI (Beacon) |
| | `dcat:theme` ≥1 | 14 + 2 | only the Beacon service and 4 FDP roots |
| | `dct:identifier` literal | 15 + 6 | 13 are **IRIs** (legacy), the rest absent |
| | `dct:publisher` (Agent) | 15 + 6 | name only |
| | `dct:description` | 1 + 0 | ✓ otherwise |
| | *(optional but failing)* `dct:modified` must carry a timezone (pattern) | 13 | the 13 legacy `…SS.fff` timestamps without `Z` |
| | *(optional but failing)* `dct:creator` Agent shape | 13 | the 13 legacy services (creator is an organisation with name only) |
| | *(roots only, optional)* `dct:conformsTo` must be an IRI | 1 | WikiPathways (blank node) |
| | `dcat:endpointURL`, `dct:license`, `dct:accessRights`, `dct:title` | ~0 | ✓ (one FDP root lacks `endpointURL`) |

The requirements that fail **in every class** are the two **nested-node** ones: **publisher** (needs `dct:identifier`, `foaf:homepage`, `foaf:mbox` mailto IRI, `foaf:name`) and **contact point** (needs `vcard:hasEmail` mailto IRI). Practice publishes the name (and sometimes a `vcard:url` for the contact) but never an email or an identifier for the organisation.

## 3. Kinds of gap (my classification; judgement calls marked)

| Gap | Entries | Kind | Notes |
|---|---:|---|---|
| `mediaType` literal → IANA IRI | 33 | **mechanical** for the 28 well-formed values (`application/json` → `…/media-types/application/json`); the 5 non-IANA values (`xlsx` ×2, `RDF`, `relational data`, `plain/text`) need a human choice | |
| `byteSize` datatype | 5 | mechanical | |
| Timestamp timezone pattern | 13 (+1) | mechanical (append `Z`) | |
| `dct:identifier` literal | 31 Dataset + 15 DataService | **mechanical** (derive from the entry's own IRI or `fdpo:metadataIdentifier`) | convert the 13 legacy IRIs to literals |
| `dcat:keyword` | 8 of 10 | mechanical (copy `dct:keyword`); 2 need new keywords | |
| `accessURL` | 8 of 12 | mechanical (copy `downloadURL`); 4 need a URL | |
| `applicableLegislation` | 33 | **one constant**: the shape's own default is the EHDS regulation `http://data.europa.eu/eli/reg/2025/327/oj`; needs a policy decision, then a bulk add | |
| `accessRights` value | 31 | **judgement**: map "no access restriction" → `PUBLIC`, "Contact the owner…" → `RESTRICTED`; review needed (ERKReg says "no access restriction" while flagged `personalData true`) | |
| Dataset `creator` | 33 | judgement (could default to the publisher); needs the full Agent shape | |
| Missing descriptions / keywords / licence / theme | 6 / 2 / 4 / 17 | **new content** (themes mostly on DataServices and FDP roots; licence on the WikiPathways Distributions) | |
| Publisher identifier / homepage / mbox | ~110 entries | **new information, but per organisation, not per record** (below) | |
| Contact email | all 113 | **new information**; 76 entries have no contact at all | |
| `endpointDescription` | 20 | new information (an OpenAPI/Swagger URL per service) | |

**Per-organisation effort.** Across the 116 entries there are **33 distinct publisher labels** and **19 distinct contact points** (76 entries have none). Some publisher labels are people (ORCID IRIs, or names such as "Rajaram Kaliyaperumal") and some are variants of one organisation (e.g. `Centre LÃ©on BÃ©rard` and `Centre LÃ©on BÃ©rard, Lyon, France`, which also shows a double-encoded UTF-8 bug on two literals). If the publisher and contact records can be defined once and shared, the new-information gap is roughly **a few dozen organisations/contacts**, not several hundred records. That is the single most important lever for the migration.

## 4. Where HealthRI, ERDERA Base and practice disagree on *vocabulary*

Not all of these fail anything (shapes are not closed), but they decide what a harmonised schema looks like.

| Concept | HealthRI | ERDERA Base | Practice |
|---|---|---|---|
| Inheritance | **none**: `Resource.ttl` is an empty shape; each class bundle is self-contained | `ResourceShape` targets `dcat:Resource`, applies to all | all 116 typed `dcat:Resource` (so Base's inheritance works, HealthRI's makes no use of it) |
| Mandatory for Distribution | `accessURL`, `license`, `title` | `accessURL`, `dct:format` IRI, `dct:rights` IRI, `byteSize` (file does not parse) | `accessURL`/`downloadURL`, `mediaType` literal |
| Distribution format | `dcat:mediaType` **IRI** (0..1) and `dct:format` IRI (0..1) | `dct:format` IRI | `dcat:mediaType` literal (33) |
| keyword | `dcat:keyword` (Dataset 1..*, DataService 0..*) | `dcat:keyword` ≥1 on all | `dcat:keyword` 30 · `dct:keyword` 22 |
| theme | `dcat:theme` ≥1 (Dataset, DataService); `dcat:themeTaxonomy` (Catalog, optional) | `dcat:theme` ≥1 on all | Catalogs `themeTaxonomy` (14) |
| version | `dcat:version` 0..1 (Dataset only); `dcat:hasVersion` is an **IRI link** to other versions; `adms:versionNotes` | `dcat:version` literal | `dct:hasVersion` **literal** (93), `dcat:version` (12) |
| identifier | `dct:identifier` literal 1..1 (Dataset, DataService) | `dct:identifier` literal 0..1 | `fdpo:metadataIdentifier` → `datacite:Identifier` node (107) |
| publisher | `foaf:Agent` (identifier, homepage, mbox, name) | `foaf:Organization` (name, description, landingPage) | `foaf:Agent` + name |
| contact | `vcard:Kind` + `vcard:hasEmail` (mailto) | `vcard:Agent` + `vcard:url` | `vcard:Agent` + `vcard:url` (live FDPs) |
| accessRights | Dataset: one of 3 EU values; DataService: IRI | IRI 0..1 | in-graph `dct:RightsStatement` node |
| licence | Distribution & DataService 1..1; Catalog 0..1; **none on Dataset** | `dct:license` 1..1 on all | on nearly all |
| language | optional (`0..*`) | mandatory 1..1 | present on 110 |
| dates | `xsd:dateTime` + timezone pattern, optional | `xsd:dateTime`, optional | 4 formats (see README) |
| Catalog homepage | `foaf:homepage` | `foaf:homePage` | `foaf:homePage` (8) |
| `healthdcatap:` namespace | `http://healthdataportal.eu/ns/health#` | `http://data.europa.eu/healthdcat-ap#` | not used |
| EHDS statements | `applicableLegislation` mandatory on Dataset; `dpv:hasPersonalData`, `dct:spatial`, `healthTheme` optional; no `healthCategory` | `healthCategory`, `dct:spatial`, `dpv:hasPersonalData`, `healthTheme` all mandatory with fixed values | none |
| Not in HealthRI | | | `fdpo:metadata*`, `dct:hasPart/isPartOf`, `rdfs:label`, `dct:conformsTo` (only optional on Dataset/Distribution/DataService, not Catalog), `ejprd:vpConnection`, `ejp:PatientRegistry`, metrics links, LDP containers |
| Only in HealthRI | | | `DatasetSeries`, `TableGroup`, `adms:identifier`, `dcat:qualifiedRelation`, `dct:provenance`, QualityCertificate, checksum, `healthdcatap:numberOfRecords` etc. (optional) |

Notes:
- **`foaf:homepage` vs `foaf:homePage`**: HealthRI uses the lower-case form, which matches my recollection of FOAF's own term. Both ERDERA Base and the 8 Catalogs that publish it use `homePage`, so those 8 values are invisible to HealthRI (not a failure, just unrecognised).
- **`dct:hasVersion`**: in HealthRI the version-link predicate is `dcat:hasVersion` (an IRI), not a literal; the 93 practice entries that carry `dct:hasVersion "1.0"` have no direct HealthRI counterpart (`dcat:version` is the literal one, Dataset only).
- **Nothing in practice is `sh:closed`-violating**, because the shapes are open; the unrecognised predicates simply would not be governed.

## 5. Preliminary read (for decision, not yet a plan)

- **HealthRI is further from practice than ERDERA Base in content, closer in structure.** It drops several of the Base's mandatory-for-everything items (no `Resource` inheritance, language/licence optional on most classes, no `Distribution` format/rights/byteSize requirement) but demands richer *agents* (email, identifier, homepage) and EU-controlled values (`accessRights`, legislation, `mediaType` IRIs).
- **Cheapest large win:** a bulk transformation can clear the mechanical items (`mediaType` IRIs, `byteSize` type, `Z` suffix, `dct:identifier` literals, `dct:keyword`→`dcat:keyword`, `downloadURL`→`accessURL`, the legislation constant). That would bring **Distributions to near-pass** (leaving 4 missing `accessURL`, 4 missing licences, and the 5 non-IANA media types that need a human choice) and clear 2 of each Dataset's typical 6 failures (identifier and legislation), a third (`accessRights`) with a reviewed mapping.
- **The real blockers are all agents:** publisher (identifier/homepage/mbox) and contact (email), plus a `dct:creator` on Datasets. Define them once per organisation (33 publisher labels, 19 contacts today) and link; that is the one thing no transformation can invent.
- **Not governed at all by HealthRI:** FDP roots (no schema; and we should *stop* typing them `dcat:DataService`, §1a) and `ejp:PatientRegistry` (ERKReg). For registries, decide whether they need a HealthRI-compatible type (e.g. `dcat:Dataset` as well).
- **Deferred, per discussion:** which FDP version Health-RI last targeted (their README says 1.16, which matches your expectation; practice runs 1.13 to 1.17) matters less than the gap analysis above; and the publisher is expected to choose the specific `vcard:Kind` subtype (their example types the contact `vcard:Kind`), so contact/agent typing is not treated as a gap here. Health-RI's own `Documents/README.md` also notes two FDP-specific cardinality adaptations (`dcat:dataset` on Catalog relaxed to 0..n; `dct:title` on Distribution mandatory), which the shapes I used already include.

## 6. Caveats specific to this comparison
- `sh:node` is applied to each value node of `dct:publisher`, `dct:creator`, `dcat:contactPoint` whatever its `rdf:type`. If instead HealthRI validates nested nodes **only** by `sh:targetClass` (`foaf:Agent`, `vcard:Kind`) without RDFS inference, then publisher nodes typed `foaf:Agent` would still be checked (and fail), but contacts typed `vcard:Agent`/`Organization` would **not** be checked, so the "contact email" failures would shrink to the 76 entries that have *no* contact at all (still a failure, as a contact is mandatory). Standard `sh:node` semantics (my primary reading, and pySHACL's) check them.
- Values are checked as harvested by the Index (e.g. `dct:accessRights` as an IRI of an in-graph node), not as a consumer would see them after FDP-side processing.
- `sh:in`, `pattern` and `datatype` were applied literally (plain literal = `xsd:string`; language-tagged literal ≠ `xsd:string`). No HealthRI shape in this directory uses `xsd:string` explicitly, so this did not matter.
- Only these four class bundles apply to practice. `DatasetSeries.ttl` and `TableGroup.ttl` were parsed but no entry has those types.
