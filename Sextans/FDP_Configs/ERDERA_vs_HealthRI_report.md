# Existing ERDERA FDPs vs. Health-RI v2.1.0 — Migration Impact Report

**Purpose:** Health-RI's Core metadata schema is much closer to HealthDCAT-AP than ERDERA's, which makes it a good intermediate target. This report estimates how far **existing ERDERA FDPs** are from it, and how disruptive migrating them would be.

The two sides compared are:

- **ERDERA (existing FDPs)** — what an ERDERA FDP configured **before** the 2026-12-01 script fix enforces, since those are the records that would be migrated. Every schema inherits the ERDERA Resource shape (`resource.shacl`), Distribution included. Catalog and Distribution use the stock FDP shapes. See §2 of `EJP_ERDERA_Shipped_vs_Declared_report.md`. Where new installs differ, the notes say so.
- **Health-RI v2.1.0** — the Health-RI Core metadata schema's FAIR Data Point SHACL bundles and their FDP wiring (`Properties.yaml`). A local copy is in `HealthRI/` (upstream commit `c61ccb2`; see `HealthRI/PROVENANCE.md`). Health-RI's separate `ValidationShape/` files were not used.

The property table (§5) was generated from the SHACL files themselves and matches properties on their **full IRIs**. Its companion file is `ERDERA_vs_HealthRI_comparison.csv` in this folder.

---

## 1. Bottom line

**Migration is mostly additive, not destructive.**

- **No stored record changes when the schemas change.** The FDP checks a record against its schema only when the record is saved (`AbstractMetadataService.update`: validate, then delete the old record and save what the client sent). A record that doesn't meet Health-RI keeps working until someone edits it. At that point the edit form requires the missing Health-RI fields.
- **Nothing ERDERA records already contain is rejected by Health-RI.** None of Health-RI's shapes are closed, so ERDERA-only properties (the VP flag, logo, ODRL policy, the fixed HealthDCAT values) don't make a record invalid. One caveat applies to editing (§3.2).
- **The real cost is information our FDPs never collected.** Chiefly that's email addresses and identifiers for publishers and contact points, plus a few per-record choices (§2.2).
- **One structural decision came first:** whether Biobank, Patient Registry and Guideline records become Health-RI Datasets. It is decided for new installs (§2.1).
- **A bug turned up along the way:** ERDERA's `healthTheme` and `healthCategory` use the wrong namespace (§4.1). This is fixed for new installs as of 2026-12-02.

Rows per migration-impact category (main record types and their agent/contact sub-records; Biobank, Patient Registry and Guideline are covered in §2.1):

| Datatype | Ask owners | Script | Fix ERDERA | Check | OK | ERDERA only | Optional (new) |
|---|---|---|---|---|---|---|---|
| Catalog | · | 1 | · | 2 | 7 | 9 | 9 |
| Dataset | 2 | 2 | 2 | 2 | 11 | 4 | 37 |
| Data Service | 3 | 1 | · | 1 | 10 | 6 | 7 |
| Distribution | 1 | 3 | · | 2 | 5 | 11 | 12 |
| Publisher / creator (agent) | 2 | 1 | · | · | 1 | 2 | 4 |
| Contact point | 1 | 1 | · | · | · | · | 1 |

Impact categories:

- **Ask owners** — Health-RI requires information existing records may lack, and it cannot be derived. A user will be asked for it on the first edit, unless we collect it beforehand.
- **Script** — can be filled or converted automatically, given a default or lookup table that someone signs off.
- **Fix ERDERA** — a defect in ERDERA's own shapes.
- **Check** — probably fine, but needs checking against real data.
- **OK** — existing ERDERA values already satisfy Health-RI.
- **ERDERA only** — not in Health-RI. It stays valid (open shapes), but see §3.2.
- **Optional (new)** — optional in Health-RI and absent from ERDERA. Nothing to do; the edit form simply offers more fields.

---

## 2. What migration would involve

### 2.1 The structural decision: Biobank, Patient Registry, Guideline

The FDP types each record with its own schema's target classes plus those of its parent schemas. An ERDERA Biobank record is therefore `ejp:Biobank` + `dcat:Resource` (and likewise for Patient Registry and Guideline), and **never `dcat:Dataset`**. Health-RI has no class for any of these.

| ERDERA record type | Properties | Health-RI equivalent |
|---|---|---|
| Biobank, Patient Registry | the ERDERA Resource properties + `ejp:populationCoverage` (0..*; one of National, International, Regional, European) | none; a Health-RI Dataset has `healthdcatap:populationCoverage` (0..*, literal) |
| Guideline | the ERDERA Resource properties only | none |

The options are:

- **Keep them as ERDERA-only record types.** Health-RI's shapes don't apply to them, and a Health-RI harvester would probably not recognise them as datasets.
- **Add `dcat:Dataset` to their target classes.** They would then have to pass Health-RI's Dataset shape, which means the same work as the Dataset rows in §5. `ejp:populationCoverage` could be mapped by script to `healthdcatap:populationCoverage`. Whether a Guideline counts as a Dataset is debatable.

**Decision (2026-12-02), applied for new installs:** the Biobank and Patient Registry schemas now **extend the Dataset schema** (`do_erdera_configuration.rb`). Their records are typed `ejp:Biobank`/`ejp:PatientRegistry` + `dcat:Dataset` + `dcat:Resource`, and their edit forms show the Dataset fields. Guideline stays a Resource. Not every ERDERA Dataset is health data (UniProt is joining as a partner), so health category, health theme, spatial coverage and personal data are now **optional on Dataset**. They are **mandatory on Biobank and Patient Registry**, through constraint-only property shapes in `biobank.shacl` and `patient-registry.shacl`. Those shapes have no `dash:editor`, so the FDP server enforces them but the web form shows each field only once. A test with pySHACL against all ERDERA shapes behaved as intended. Existing FDPs pick up the new typing only through a schema update, and each record only when it is next saved. The Catalog now links Biobanks and Patient Registries with `dcat:dataset` (DCAT, HealthDCAT-AP and Health-RI harvesters expect it) instead of `dct:hasPart`; Guidelines keep `dct:hasPart`. Like any Dataset, Biobanks and Patient Registries can now hold Distributions, linked with `dcat:distribution`. All of this was checked end-to-end on a sandbox ERDERA FDP, including creating a Biobank through the web form.

**FDP bug found on the sandbox: Catalogs that can't be deleted.** When a Catalog is deleted, the FDP deletes its children by link predicate only. If several child types share a predicate, as Dataset, Biobank and Patient Registry share `dcat:dataset` (and Biobank, Guideline and Patient Registry shared `dct:hasPart` on existing FDPs), the same child is reached more than once. The second attempt fails with 404, the delete stops partway, and the Catalog can never be deleted afterwards. This affects existing ERDERA FDPs too, for any Catalog containing a Biobank, Patient Registry or Guideline. It is still present in upstream FAIRDataPoint. A fix (each child deleted once, with its own resource definition; links to children that no longer exist skipped) is in the `markwilkinson/FAIRDataPoint` fork and offered upstream as a pull request. On the sandbox, running the fork rebuilt on the latest upstream code, it deleted the Catalogs that the old version had left stuck, and whole-Catalog deletes removed all children and their Distributions.

**FDP web client limitations seen in the sandbox:** the client lower-cases field labels after the first letter, so example IRIs must go in `sh:description`, never in `sh:name`; it shows the bare constraint IRI instead of `sh:message`; and fields made mandatory only by a subclass shape (e.g. Biobank) get no red star, although the error appears as soon as the field is touched.

### 2.2 What a user will be asked for on first edit

These are the "Ask owners" rows, grouped by record type.

| Record type | Information Health-RI requires that ERDERA does not (or not as mandatory) |
|---|---|
| Catalog, Dataset, Data Service | contact point **email** (`vcard:hasEmail`, a `mailto:` IRI); ERDERA's contact point has only a URL |
| Catalog, Dataset, Data Service (publisher), Dataset (creator) | publisher/creator **email** (`foaf:mbox`) and at least one **identifier** (`dct:identifier`, e.g. a ROR ID) |
| Dataset | `dct:creator` (new, at least one); `dct:accessRights`, chosen from PUBLIC / RESTRICTED / NON_PUBLIC |
| Data Service | `dcat:endpointURL`, `dcat:endpointDescription`, `dct:accessRights` (any IRI) |
| Distribution | `dcat:accessURL`, where missing |

**Assumption to check:** within one FDP, the publisher and contact point are probably the same for most records. If so, the agent and contact details could be collected **once per FDP** and written into every record by script. Only the per-record items (Dataset creator and access rights, Data Service endpoints, missing access URLs) would then reach individual editors. That would shrink the burden considerably.

### 2.3 What a script can do, given a sign-off

- `dcatap:applicableLegislation` (Dataset, 1..*): a default for every ERDERA Dataset, e.g. the EHDS Regulation's ELI.
- `dct:identifier` (Dataset, Data Service, 1..1): the record's own IRI, or an existing identifier.
- Predicate renames: Catalog `foaf:homePage` → `foaf:homepage`; contact `vcard:url` → `vcard:hasURL`; Organisation `dcat:landingPage` → agent `foaf:homepage`.
- Distribution conversions: text `dcat:format` → `dct:format` (EU file-type IRIs) and text `dcat:mediaType` → IANA media-type IRIs, each via a lookup table; `dcat:byteSize` retyped as `xsd:nonNegativeInteger`.
- ERDERA's wrongly-namespaced `healthTheme` → `healthdcatap:healthTheme` (§4.1).

---

## 3. Before migrating anything: two things to test

### 3.1 Date values
Health-RI requires `dct:issued` and `dct:modified` to be full timestamps (`YYYY-MM-DDThh:mm:ss` plus a timezone). ERDERA's form uses a date-picker editor, which may have stored dates without a time. Existing values need checking.

### 3.2 Whether the FDP editor keeps properties that aren't in the schema
When a record is saved, the FDP replaces it with exactly what the client sent. If the web form only sends the fields its schema describes, then switching an FDP to pure Health-RI schemas would **silently drop ERDERA-only properties, including the VP-discoverable flag, the first time each record is edited**. I have not tested this (the FDP web client isn't in this workspace). A test on a sandbox FDP would settle it: add an extra property to a record, edit the record in the UI, and see whether the property survives.

---

## 4. Recommended target and ERDERA-side fixes

**Target "Health-RI + ERDERA extensions", not pure Health-RI.** Use Health-RI's bundles as the base and add the properties ERDERA needs to keep, at minimum `ejp:vpConnection`, for the Virtual Platform. Because Health-RI's shapes are open, records carrying these extensions still validate against Health-RI. This also avoids the risk in §3.2. Health-RI's FDP wiring already matches ERDERA's in two respects: Distribution does not extend Resource, and Data Service hangs under Distribution via `dcat:accessService`.

### 4.1 Fixed for new installs (2026-12-02): wrong HealthDCAT-AP namespace in `dataset.shacl`
`dataset.shacl` binds `healthdcatap:` to `http://data.europa.eu/healthdcat-ap#` (shown as `hdcap-eu:` in §5). HealthDCAT-AP R7 and Health-RI both use `http://healthdataportal.eu/ns/health#`. So ERDERA's mandatory `healthTheme` and `healthCategory` are **not** the HealthDCAT-AP properties, and no HealthDCAT-AP consumer will recognise them. The fixed `healthCategory` value (`http://data.europa.eu/healthdcat-ap/vocabulary#RareDiseaseData`) does not exist either. The EHDS Art. 51 Health Categories vocabulary has 17 terms, and none is rare disease; the closest are EINS (biobanks), MRMR (medical registries) and PHDR (population-based registries). HealthDCAT-AP Release 7 points to these terms on an acceptance host that currently returns an empty vocabulary. Release 8 uses the production host `https://hdeu-dcat.data.health.europa.eu/resource/authority/healthcategories/`, which is what ERDERA now uses. Health-RI v2.1.0 has no `healthCategory` at all, although R7 makes it 1..*.

The ERDERA shapes now use the correct namespace (all four files that bind the prefix). Existing records still carry the old predicates and need renaming by script when those FDPs are migrated.

### 4.2 Other alignments for new installs
- `distribution.shacl`: **decision (2026-12-02): keep `dcat:accessURL` at 1..*.** A fail-over access URL is a natural thing to provide. Health-RI allows only one, so a Distribution with two access URLs would fail Health-RI validation; this is a deliberate, known difference. Consider making `dct:format`, `dct:rights` and `dcat:byteSize` optional, as in Health-RI. `dct:description` is already optional (2026-12-01).
- Title and description: ERDERA allows one value; Health-RI allows one per language. Relaxing `maxCount 1` costs nothing and avoids rejecting multilingual records.

---

## 5. Property-by-property comparison

How to read the table:

- **ERDERA cardinality** is what existing FDPs enforce.
- **Datatype** is the record type, or the sub-record for the agent and contact-point tables.
- Each note starts with the migration-impact category (§1).
- Prefixes are as usual, plus: `hdcap-eu:` = `http://data.europa.eu/healthdcat-ap#` (ERDERA's incorrect namespace); `healthdcatap:` = `http://healthdataportal.eu/ns/health#`; `hri:` = `https://w3id.org/health-ri/metadata-vocabulary#`; `ejp:` = `https://w3id.org/ejp-rd/vocabulary#`; `schema:` = `https://schema.org/`.

### 5.1 Catalog

| Datatype | ERDERA facet | Cardinality | Health-RI facet | Cardinality | Notes |
|---|---|---|---|---|---|
| Catalog | foaf:homePage | 0..1 | foaf:homepage | 0..1 | **Script.** Same role, different predicate: rename foaf:homePage → foaf:homepage. The stock FDP Catalog shape uses foaf:homePage, which is not a FOAF term. |
| Catalog | dct:issued | 0..1 | dct:issued | 0..1 | **Check.** Health-RI: must be a full timestamp (YYYY-MM-DDThh:mm:ss + timezone). Check existing values: the FDP date picker may have stored dates without a time. |
| Catalog | dct:modified | 0..1 | dct:modified | 0..1 | **Check.** Health-RI: must be a full timestamp (YYYY-MM-DDThh:mm:ss + timezone). Check existing values (see dct:issued). |
| Catalog | dcat:contactPoint | 1..1 | dcat:contactPoint | 1..1 | **OK.** Value must conform to Health-RI's KindShape (see "Contact point"). |
| Catalog | dcat:themeTaxonomy | 0..* | dcat:themeTaxonomy | 0..* | **OK.** |
| Catalog | dct:description | 1..1 | dct:description | 1..* | **OK.** ERDERA allows only one value. |
| Catalog | dct:language | 1..1 | dct:language | 0..* | **OK.** ERDERA allows only one value. |
| Catalog | dct:license | 1..1 | dct:license | 0..1 | **OK.** |
| Catalog | dct:publisher | 1..1 | dct:publisher | 1..1 | **OK.** Value must conform to Health-RI's AgentShape (see "Publisher / creator (agent)"). |
| Catalog | dct:title | 1..1 | dct:title | 1..* | **OK.** ERDERA allows only one value. |
| Catalog | dcat:keyword | 1..* | — | — | **ERDERA only.** Health-RI has no keyword on Catalog. |
| Catalog | dcat:landingPage | 0..1 | — | — | **ERDERA only.** |
| Catalog | dcat:theme | 1..* | — | — | **ERDERA only.** Health-RI has no theme on Catalog (only dcat:themeTaxonomy). |
| Catalog | dcat:version | 0..1 | — | — | **ERDERA only.** |
| Catalog | dct:accessRights | 0..1 | — | — | **ERDERA only.** |
| Catalog | dct:identifier | 0..1 | — | — | **ERDERA only.** |
| Catalog | ejp:vpConnection | 0..1 | — | — | **ERDERA only.** ERDERA allows only: https://w3id.org/ejp-rd/vocabulary#VPDiscoverable. Needed by the EJP/ERDERA Virtual Platform; keep as an ERDERA extension (§3). |
| Catalog | foaf:logo | 0..1 | — | — | **ERDERA only.** |
| Catalog | odrl:hasPolicy | 0..1 | — | — | **ERDERA only.** |
| Catalog | — | — | dcat:catalog | 0..* | **Optional (new).** |
| Catalog | — | — | dcat:dataset | 0..* | **Optional (new).** Child link written by the FDP. |
| Catalog | — | — | dcat:service | 0..* | **Optional (new).** Child link written by the FDP; ERDERA already links its top-level Data Service this way. |
| Catalog | — | — | dcatap:applicableLegislation | 0..* | **Optional (new).** |
| Catalog | — | — | dct:creator | 0..* | **Optional (new).** Value must conform to Health-RI's AgentShape (see "Publisher / creator (agent)"). |
| Catalog | — | — | dct:hasPart | 0..* | **Optional (new).** Child link written by the FDP; ERDERA already links Biobank, Patient Registry and Guideline this way. |
| Catalog | — | — | dct:rights | 0..1 | **Optional (new).** |
| Catalog | — | — | dct:spatial | 0..* | **Optional (new).** |
| Catalog | — | — | dct:temporal | 0..* | **Optional (new).** Value must conform to Health-RI's PeriodOfTimeShape. |

### 5.2 Dataset

| Datatype | ERDERA facet | Cardinality | Health-RI facet | Cardinality | Notes |
|---|---|---|---|---|---|
| Dataset | dct:accessRights | 0..1 | dct:accessRights | 1..1 | **Ask owners.** Controlled vocabulary: PUBLIC, RESTRICTED, NON_PUBLIC. ERDERA's form suggests an EJP licence URL here, which is not in the list, so existing values cannot be reused. |
| Dataset | — | — | dct:creator | 1..* | **Ask owners.** Value must conform to Health-RI's AgentShape (see "Publisher / creator (agent)"). New in Health-RI. Owners could agree to reuse the publisher, but the agent then still needs an email and identifier (see Publisher / creator). |
| Dataset | — | — | dcatap:applicableLegislation | 1..* | **Script.** Could default to the EHDS Regulation's ELI for every ERDERA Dataset (needs sign-off). The mapping CSV notes that Health-RI v2 requires the EHDS ELI to be included. |
| Dataset | dct:identifier | 0..1 | dct:identifier | 1..1 | **Script.** Could default to the record's own IRI, or keep an existing ERDERA identifier where one exists. |
| Dataset | hdcap-eu:healthCategory | 1..* | — | — | **Fix ERDERA.** Wrong namespace (see healthdcatap:healthTheme), so this is not HealthDCAT-AP's healthCategory, and its fixed value RareDiseaseData does not exist in the EHDS Art. 51 Health Categories vocabulary (17 terms; none is rare disease). Health-RI v2.1.0 has no healthCategory at all, although R7 makes it 1..*. FIXED for new installs (2026-12-02): healthdcatap:healthCategory, optional on Dataset (from the 17 terms), mandatory on Biobank and Patient Registry (owner chooses, e.g. EINS / MRMR). |
| Dataset | hdcap-eu:healthTheme | 1..* | healthdcatap:healthTheme | 0..* | **Fix ERDERA.** Wrong namespace in ERDERA: dataset.shacl binds healthdcatap: to http://data.europa.eu/healthdcat-ap#, but HealthDCAT-AP R7 and Health-RI use http://healthdataportal.eu/ns/health#. So ERDERA's property is not this one. Fix dataset.shacl; rename the predicate in existing records (scriptable). ERDERA fixes the value to Wikidata Q55789681 (rare disease); Health-RI's usage notes also reference Wikidata. FIXED for new installs (2026-12-02): correct namespace; optional on Dataset, mandatory (with Q55789681) on Biobank and Patient Registry. |
| Dataset | dct:issued | 0..1 | dct:issued | 0..1 | **Check.** Health-RI: must be a full timestamp (YYYY-MM-DDThh:mm:ss + timezone). Check existing values: the FDP date picker may have stored dates without a time. |
| Dataset | dct:modified | 0..1 | dct:modified | 0..1 | **Check.** Health-RI: must be a full timestamp (YYYY-MM-DDThh:mm:ss + timezone). Check existing values (see dct:issued). |
| Dataset | dcat:contactPoint | 1..1 | dcat:contactPoint | 1..1 | **OK.** Value must conform to Health-RI's KindShape (see "Contact point"). |
| Dataset | dcat:keyword | 1..* | dcat:keyword | 1..* | **OK.** |
| Dataset | dcat:landingPage | 0..1 | dcat:landingPage | 0..* | **OK.** ERDERA allows only one value. |
| Dataset | dcat:theme | 1..* | dcat:theme | 1..* | **OK.** |
| Dataset | dcat:version | 0..1 | dcat:version | 0..1 | **OK.** |
| Dataset | dct:description | 1..1 | dct:description | 1..* | **OK.** ERDERA allows only one value. |
| Dataset | dct:language | 1..1 | dct:language | 0..* | **OK.** ERDERA allows only one value. |
| Dataset | dct:publisher | 1..1 | dct:publisher | 1..1 | **OK.** Value must conform to Health-RI's AgentShape (see "Publisher / creator (agent)"). |
| Dataset | dct:spatial | 1..* | dct:spatial | 0..* | **OK.** ERDERA fixes the value to <http://data.europa.eu/nuts/code/EU>. Fixed value is fine for Health-RI. New installs (2026-12-02): optional on Dataset; EU required only on Biobank and Patient Registry. |
| Dataset | dct:title | 1..1 | dct:title | 1..* | **OK.** ERDERA allows only one value. |
| Dataset | dpv:hasPersonalData | 1..* | dpv:hasPersonalData | 0..* | **OK.** ERDERA fixes the value to dpv:HealthData. Fixed value is fine for Health-RI. New installs (2026-12-02): optional on Dataset; HealthData required only on Biobank and Patient Registry. |
| Dataset | dct:license | 1..1 | — | — | **ERDERA only.** Health-RI puts the licence on Distribution (1..1), not on Dataset. |
| Dataset | ejp:vpConnection | 0..1 | — | — | **ERDERA only.** ERDERA allows only: https://w3id.org/ejp-rd/vocabulary#VPDiscoverable. Needed by the EJP/ERDERA Virtual Platform; keep as an ERDERA extension (§3). |
| Dataset | foaf:logo | 0..1 | — | — | **ERDERA only.** |
| Dataset | odrl:hasPolicy | 0..1 | — | — | **ERDERA only.** |
| Dataset | — | — | adms:identifier | 0..* | **Optional (new).** Value must conform to Health-RI's IdentifierShape. |
| Dataset | — | — | adms:sample | 0..* | **Optional (new).** Health-RI 'Sample Distribution' child resource. |
| Dataset | — | — | adms:status | 0..1 | **Optional (new).** |
| Dataset | — | — | adms:versionNotes | 0..* | **Optional (new).** |
| Dataset | — | — | dcat:distribution | 0..* | **Optional (new).** Child link written by the FDP. |
| Dataset | — | — | dcat:hasVersion | 0..* | **Optional (new).** |
| Dataset | — | — | dcat:inSeries | 0..* | **Optional (new).** Health-RI 'Dataset Series' child resource. |
| Dataset | — | — | dcat:qualifiedRelation | 0..* | **Optional (new).** Value must conform to Health-RI's RelationshipShape. |
| Dataset | — | — | dcat:temporalResolution | 0..1 | **Optional (new).** |
| Dataset | — | — | dct:accrualPeriodicity | 0..1 | **Optional (new).** |
| Dataset | — | — | dct:alternative | 0..* | **Optional (new).** |
| Dataset | — | — | dct:conformsTo | 0..* | **Optional (new).** |
| Dataset | — | — | dct:isReferencedBy | 0..* | **Optional (new).** |
| Dataset | — | — | dct:provenance | 0..* | **Optional (new).** Value must conform to Health-RI's ProvenanceStatementShape. |
| Dataset | — | — | dct:source | 0..* | **Optional (new).** |
| Dataset | — | — | dct:temporal | 0..* | **Optional (new).** Value must conform to Health-RI's PeriodOfTimeShape. |
| Dataset | — | — | dct:type | 0..* | **Optional (new).** |
| Dataset | — | — | dpv:hasLegalBasis | 0..* | **Optional (new).** |
| Dataset | — | — | dpv:hasPurpose | 0..* | **Optional (new).** |
| Dataset | — | — | dqv:hasQualityAnnotation | 0..* | **Optional (new).** Value must conform to Health-RI's QualityCertificateShape. |
| Dataset | — | — | edam:has_topic | 0..* | **Optional (new).** |
| Dataset | — | — | foaf:page | 0..* | **Optional (new).** |
| Dataset | — | — | healthdcatap:analytics | 0..* | **Optional (new).** Health-RI 'Analytics Distribution' child resource. |
| Dataset | — | — | healthdcatap:hasCodeValues | 0..* | **Optional (new).** |
| Dataset | — | — | healthdcatap:hasCodingSystem | 0..* | **Optional (new).** |
| Dataset | — | — | healthdcatap:hasVariables | 0..* | **Optional (new).** Health-RI 'Variable' (Table Group) child resource. |
| Dataset | — | — | healthdcatap:maxTypicalAge | 0..1 | **Optional (new).** |
| Dataset | — | — | healthdcatap:minTypicalAge | 0..1 | **Optional (new).** |
| Dataset | — | — | healthdcatap:numberOfRecords | 0..1 | **Optional (new).** |
| Dataset | — | — | healthdcatap:numberOfUniqueIndividuals | 0..1 | **Optional (new).** |
| Dataset | — | — | healthdcatap:populationCoverage | 0..* | **Optional (new).** ERDERA Biobank and Patient Registry use ejp:populationCoverage (National, International, Regional, European); mappable by script if they become Datasets (§2.1). |
| Dataset | — | — | healthdcatap:retentionPeriod | 0..1 | **Optional (new).** Value must conform to Health-RI's PeriodOfTimeShape. |
| Dataset | — | — | hri:anatomicalLocationCovered | 0..* | **Optional (new).** Health-RI: IRI must be SNOMED CT. |
| Dataset | — | — | hri:healthConditionOfInterest | 0..* | **Optional (new).** Health-RI: IRI must be SNOMED CT, ICD-10, ICD-11 or ORPHA. |
| Dataset | — | — | prov:qualifiedAttribution | 0..* | **Optional (new).** Value must conform to Health-RI's AttributionShape. |
| Dataset | — | — | prov:wasGeneratedBy | 0..* | **Optional (new).** Value must conform to Health-RI's ActivityShape. |
| Dataset | — | — | schema:measurementTechnique | 0..* | **Optional (new).** |

### 5.3 Data Service

| Datatype | ERDERA facet | Cardinality | Health-RI facet | Cardinality | Notes |
|---|---|---|---|---|---|
| Data Service | dcat:endpointDescription | 0..1 | dcat:endpointDescription | 1..1 | **Ask owners.** For example an OpenAPI document or a SPARQL service description. |
| Data Service | dcat:endpointURL | 0..1 | dcat:endpointURL | 1..1 | **Ask owners.** Mandatory in EJP-RD v1.0 too; ERDERA made it optional. |
| Data Service | dct:accessRights | 0..1 | dct:accessRights | 1..1 | **Ask owners.** Any IRI (Health-RI removed the fixed list for Data Services in v2.1.0). |
| Data Service | dct:identifier | 0..1 | dct:identifier | 1..1 | **Script.** Could default to the record's own IRI. |
| Data Service | dct:modified | 0..1 | dct:modified | 0..1 | **Check.** Health-RI: must be a full timestamp (YYYY-MM-DDThh:mm:ss + timezone). Check existing values: the FDP date picker may have stored dates without a time. |
| Data Service | dcat:contactPoint | 1..1 | dcat:contactPoint | 1..1 | **OK.** Value must conform to Health-RI's KindShape (see "Contact point"). |
| Data Service | dcat:keyword | 1..* | dcat:keyword | 0..* | **OK.** |
| Data Service | dcat:landingPage | 0..1 | dcat:landingPage | 0..* | **OK.** ERDERA allows only one value. |
| Data Service | dcat:servesDataset | 0..1 | dcat:servesDataset | 0..* | **OK.** ERDERA allows only one value. |
| Data Service | dcat:theme | 1..* | dcat:theme | 1..* | **OK.** |
| Data Service | dct:description | 1..1 | dct:description | 1..* | **OK.** ERDERA allows only one value. |
| Data Service | dct:language | 1..1 | dct:language | 0..* | **OK.** ERDERA allows only one value. |
| Data Service | dct:license | 1..1 | dct:license | 1..1 | **OK.** |
| Data Service | dct:publisher | 1..1 | dct:publisher | 1..1 | **OK.** Value must conform to Health-RI's AgentShape (see "Publisher / creator (agent)"). |
| Data Service | dct:title | 1..1 | dct:title | 1..* | **OK.** ERDERA allows only one value. |
| Data Service | dcat:version | 0..1 | — | — | **ERDERA only.** |
| Data Service | dct:issued | 0..1 | — | — | **ERDERA only.** |
| Data Service | dct:type | 0..* | — | — | **ERDERA only.** Not in Health-RI's Data Service shape. |
| Data Service | ejp:vpConnection | 0..1 | — | — | **ERDERA only.** ERDERA allows only: https://w3id.org/ejp-rd/vocabulary#VPDiscoverable. Needed by the EJP/ERDERA Virtual Platform; keep as an ERDERA extension (§3). |
| Data Service | foaf:logo | 0..1 | — | — | **ERDERA only.** |
| Data Service | odrl:hasPolicy | 0..1 | — | — | **ERDERA only.** |
| Data Service | — | — | adms:identifier | 0..* | **Optional (new).** Value must conform to Health-RI's IdentifierShape. |
| Data Service | — | — | dcatap:applicableLegislation | 0..* | **Optional (new).** |
| Data Service | — | — | dcatap:hvdCategory | 0..* | **Optional (new).** |
| Data Service | — | — | dct:conformsTo | 0..* | **Optional (new).** |
| Data Service | — | — | dct:creator | 0..* | **Optional (new).** Value must conform to Health-RI's AgentShape (see "Publisher / creator (agent)"). |
| Data Service | — | — | dct:format | 0..* | **Optional (new).** |
| Data Service | — | — | dct:rights | 0..* | **Optional (new).** |

### 5.4 Distribution

| Datatype | ERDERA facet | Cardinality | Health-RI facet | Cardinality | Notes |
|---|---|---|---|---|---|
| Distribution | dcat:accessURL | 0..1 | dcat:accessURL | 1..1 | **Ask owners.** Only for Distributions that lack one; existing FDPs never required it. Decision (2026-12-02): distribution.shacl keeps 1..* (more than Health-RI's maximum of 1) because a fail-over access URL is a natural thing to provide. A Distribution with two access URLs would fail Health-RI's maxCount, so this is a deliberate, known difference. New installs (distribution.shacl, 2026-12-01): 1..*. |
| Distribution | dcat:byteSize | 0..1 | dcat:byteSize | 0..1 | **Script.** Range differs: ERDERA literal, Health-RI xsd:nonNegativeInteger. Retype existing values as xsd:nonNegativeInteger (check they are plain numbers). New installs (distribution.shacl, 2026-12-01): 1..1. |
| Distribution | dcat:mediaType | 1..1 | dcat:mediaType | 0..1 | **Script.** Range differs: ERDERA literal, Health-RI IRI. Existing values are text; map to IANA media-type IRIs with a lookup table. New installs (distribution.shacl, 2026-12-01): 0..1. |
| Distribution | dcat:format | 0..1 | dct:format | 0..1 | **Script.** Same role, different predicate: rename dcat:format → dct:format. Range differs: ERDERA literal, Health-RI IRI. Existing FDPs store this as text under the stock FDP's dcat:format (not a DCAT term). Map to EU file-type authority IRIs with a lookup table. distribution.shacl (new installs) already uses dct:format. |
| Distribution | dct:issued | 0..1 | dct:issued | 0..1 | **Check.** Health-RI: must be a full timestamp (YYYY-MM-DDThh:mm:ss + timezone). Check existing values: the FDP date picker may have stored dates without a time. |
| Distribution | dct:modified | 0..1 | dct:modified | 0..1 | **Check.** Health-RI: must be a full timestamp (YYYY-MM-DDThh:mm:ss + timezone). Check existing values (see dct:issued). |
| Distribution | dcat:downloadURL | 0..1 | dcat:downloadURL | 0..1 | **OK.** New installs (distribution.shacl, 2026-12-01): 0..*. |
| Distribution | dct:description | 1..1 | dct:description | 0..* | **OK.** Optional in both for new installs; the ERDERA Benchmarking Algorithm treats a missing Distribution description as an accepted special case. ERDERA allows only one value. New installs (distribution.shacl, 2026-12-01): 0..1. |
| Distribution | dct:language | 1..1 | dct:language | 0..* | **OK.** ERDERA allows only one value. |
| Distribution | dct:license | 1..1 | dct:license | 1..1 | **OK.** |
| Distribution | dct:title | 1..1 | dct:title | 1..* | **OK.** ERDERA allows only one value. |
| Distribution | dcat:contactPoint | 1..1 | — | — | **ERDERA only.** Present on existing FDPs only because Distribution inherits the ERDERA Resource there; not in distribution.shacl (new installs). |
| Distribution | dcat:keyword | 1..* | — | — | **ERDERA only.** Present on existing FDPs only because Distribution inherits the ERDERA Resource there; not in distribution.shacl (new installs). |
| Distribution | dcat:landingPage | 0..1 | — | — | **ERDERA only.** Present on existing FDPs only because Distribution inherits the ERDERA Resource there; not in distribution.shacl (new installs). |
| Distribution | dcat:theme | 1..* | — | — | **ERDERA only.** Present on existing FDPs only because Distribution inherits the ERDERA Resource there; not in distribution.shacl (new installs). |
| Distribution | dcat:version | 0..1 | — | — | **ERDERA only.** Present on existing FDPs only because Distribution inherits the ERDERA Resource there; not in distribution.shacl (new installs). |
| Distribution | dct:accessRights | 0..1 | — | — | **ERDERA only.** |
| Distribution | dct:identifier | 0..1 | — | — | **ERDERA only.** Present on existing FDPs only because Distribution inherits the ERDERA Resource there; not in distribution.shacl (new installs). |
| Distribution | dct:publisher | 1..1 | — | — | **ERDERA only.** Present on existing FDPs only because Distribution inherits the ERDERA Resource there; not in distribution.shacl (new installs). |
| Distribution | ejp:vpConnection | 0..1 | — | — | **ERDERA only.** ERDERA allows only: https://w3id.org/ejp-rd/vocabulary#VPDiscoverable. Kept in distribution.shacl as an ERDERA extension (§3). |
| Distribution | foaf:logo | 0..1 | — | — | **ERDERA only.** Present on existing FDPs only because Distribution inherits the ERDERA Resource there; not in distribution.shacl (new installs). |
| Distribution | odrl:hasPolicy | 0..1 | — | — | **ERDERA only.** |
| Distribution | — | — | adms:status | 0..1 | **Optional (new).** Controlled vocabulary: COMPLETED, DEVELOP, WITHDRAWN, PLANNED, ARCHIVE, ONGOING, REQUIRED, OP_DATPRO, DEPRECATED. |
| Distribution | — | — | dcat:accessService | 0..1 | **Optional (new).** ERDERA already links its Data Service this way (FDP child relation). |
| Distribution | — | — | dcat:compressFormat | 0..1 | **Optional (new).** |
| Distribution | — | — | dcat:packageFormat | 0..1 | **Optional (new).** |
| Distribution | — | — | dcat:temporalResolution | 0..1 | **Optional (new).** |
| Distribution | — | — | dcatap:applicableLegislation | 0..* | **Optional (new).** |
| Distribution | — | — | dcatap:availability | 0..1 | **Optional (new).** |
| Distribution | — | — | dct:conformsTo | 0..* | **Optional (new).** |
| Distribution | — | — | dct:rights | 0..1 | **Optional (new).** |
| Distribution | — | — | foaf:page | 0..* | **Optional (new).** |
| Distribution | — | — | healthdcatap:retentionPeriod | 0..1 | **Optional (new).** Value must conform to Health-RI's PeriodOfTimeShape. |
| Distribution | — | — | spdx:checksum | 0..1 | **Optional (new).** Value must conform to Health-RI's ChecksumShape. |

### 5.5 Publisher / creator (agent)

ERDERA: `OrgShape` (the value of `dct:publisher`). Health-RI: `AgentShape` (the value of `dct:publisher`, and of `dct:creator`).

| Datatype | ERDERA facet | Cardinality | Health-RI facet | Cardinality | Notes |
|---|---|---|---|---|---|
| Publisher / creator (agent) | — | — | dct:identifier | 1..* | **Ask owners.** For example a ROR ID for organisations. |
| Publisher / creator (agent) | — | — | foaf:mbox | 1..1 | **Ask owners.** Health-RI: must be a mailto: IRI. ERDERA collects no email for publishers. |
| Publisher / creator (agent) | dcat:landingPage | 1..1 | foaf:homepage | 1..1 | **Script.** Same role, different predicate: rename dcat:landingPage → foaf:homepage. Copy ERDERA's Organisation dcat:landingPage. |
| Publisher / creator (agent) | foaf:name | 1..1 | foaf:name | 1..* | **OK.** ERDERA allows only one value. |
| Publisher / creator (agent) | dct:description | 1..1 | — | — | **ERDERA only.** Health-RI's agent has no description; healthdcatap:publishernote is the nearest field. |
| Publisher / creator (agent) | foaf:logo | 0..1 | — | — | **ERDERA only.** |
| Publisher / creator (agent) | — | — | dct:spatial | 0..* | **Optional (new).** |
| Publisher / creator (agent) | — | — | dct:type | 0..1 | **Optional (new).** |
| Publisher / creator (agent) | — | — | healthdcatap:publishernote | 0..1 | **Optional (new).** |
| Publisher / creator (agent) | — | — | healthdcatap:publishertype | 0..1 | **Optional (new).** |

### 5.6 Contact point

ERDERA: `AgentShape` on `vcard:Agent`. Health-RI: `KindShape` on `vcard:Kind`.

| Datatype | ERDERA facet | Cardinality | Health-RI facet | Cardinality | Notes |
|---|---|---|---|---|---|
| Contact point | — | — | vcard:hasEmail | 1..1 | **Ask owners.** Health-RI: must be a mailto: IRI. ERDERA's contact point has only a URL. This is needed for every Catalog, Dataset and Data Service. |
| Contact point | vcard:url | 1..1 | vcard:hasURL | 0..* | **Script.** Same role, different predicate: rename vcard:url → vcard:hasURL. Rename only. FIXED for new installs (2026-12-17): the ERDERA shape now uses vcard:hasURL. |
| Contact point | — | — | vcard:fn | 0..1 | **Optional (new).** |

---

## 6. Not verified, and suggested next steps

1. **Measure on real data.** Harvest the metadata from the existing ERDERA FDPs and validate it against these Health-RI shapes with pySHACL. That gives violation counts per property and per FDP: the actual number of emails, identifiers and choices to collect.
2. **Test the FDP editor** (§3.2) on a sandbox before any schema switch.
3. **Decide on Biobank, Patient Registry and Guideline** (§2.1).
4. **Check compatibility.** Health-RI states its bundles target FDP reference implementation 1.16; compatibility with our FDP version needs to be checked.
5. **Health-RI's `ValidationShape/` files** were not compared; they may be stricter than the FDP bundles.

---

*Generated 2026-12-02 (updated the same day) from `ERDERA_Base/Schemas/*.shacl`, the stock FDP Catalog/Distribution shapes (FAIRDataPoint source, migrations 0016/0017), and Health-RI v2.1.0 (`HealthRI/`). Mark Wilkinson set the direction: Health-RI as the intermediate target on the way to HealthDCAT-AP, and the question of how disruptive migrating existing FDPs would be. He also decided that Distribution `dct:description` need not be mandatory, with the ERDERA Benchmarking Algorithm handling it as a special case. He decided to keep more than one Distribution access URL (fail-over), and that the Catalog should link Biobanks and Patient Registries with `dcat:dataset` instead of `dct:hasPart`, now that they are Datasets. He caught that the health-related Dataset properties had wrongly been made mandatory for all Datasets, since not all ERDERA datasets are health data (e.g. UniProt), and decided that Biobank and Patient Registry should extend Dataset and carry those properties as mandatory, with the health category chosen by the owner.*
