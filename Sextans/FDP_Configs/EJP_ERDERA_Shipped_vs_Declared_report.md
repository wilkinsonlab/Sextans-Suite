# ERDERA SHACL vs. EJP-RD v1.0 ShEx — Comparison Report

**Purpose:** Before the HealthDCAT-AP transition analysis, this sets out a shared starting point between you and your colleague: where does the metadata model an ERDERA FDP actually **enforces** differ from the **EJP-RD v1.0** model it grew out of?

The two sides compared are:

- **EJP-RD v1.0** — the published EJP-RD v1.0 ShEx specification ([ejp-rd-vp/resource-metadata-schema](https://github.com/ejp-rd-vp/resource-metadata-schema)), as transcribed in columns 1–5 (source class, property, label, ShEx cardinality, ShEx range), rows 4–39, of `EJPRD v1 Metadata Model vs HealthDCAT-AP v7(EJP_to_HealthDCAT_R7).csv`. This is a fixed release of the model, not a description of what ERDERA ships. Where ERDERA differs from it, the specification is not "wrong" or "stale"; the two have simply diverged. The transcription in the CSV has not been re-checked against the ShEx source for this report.
- **ERDERA** — what a freshly configured ERDERA FDP enforces: the SHACL in `ERDERA_Base/Schemas/`, combined with the schema inheritance that `ERDERA_Base/do_erdera_configuration.rb` and the stock FDP set up between them (§1).

A difference is reported as a difference. It is called deliberate only where there is evidence for that, such as a code comment or a DCAT rule. Otherwise, whether it was intended is an open question for §5.

Row-by-row detail is in the companion file `EJP_ERDERA_Shipped_vs_Declared_comparison.csv` in this folder. Row numbers in this report are the mapping CSV's row numbers.

---

## 1. How ERDERA's effective shapes are assembled

An FDP validates a record against its schema **plus every schema that schema extends**. The script replaces the stock Resource schema with `resource.shacl`, so every schema that extends Resource inherits the ERDERA Resource requirements.

| FDP schema | Definition installed by the script | Extends |
|---|---|---|
| Resource | `resource.shacl` | — |
| Dataset | `dataset.shacl` | Resource (stock FDP wiring) |
| Data Service | `data-service.shacl` | Resource (stock FDP wiring) |
| Catalog | `catalog.shacl` | Resource (stock FDP wiring) |
| Biobank, Patient Registry, Guideline | `biobank.shacl`, `patient-registry.shacl`, `guideline.shacl` | Resource (set by the script) |
| Distribution | `distribution.shacl` | **nothing** — the script removes the stock Resource parent |

**Distribution does not extend Resource.** In DCAT 3, `dcat:Distribution` is not a subclass of `dcat:Resource`, and inheriting the ERDERA Resource shape would force theme, keyword, language, publisher and contactPoint onto every Distribution. DCAT 3 does define title, description and license directly on Distribution, though, so `distribution.shacl` declares them itself (§1b).

### 1a. Resource-level properties (apply to every schema above except Distribution)

| Property | ERDERA cardinality | Notes |
|---|---|---|
| dct:title | 1..1 | mandatory, exactly one |
| dct:description | 1..1 | mandatory, exactly one (code comment: "updated to mandatory") |
| dcat:landingPage | 0..1 | optional |
| ejp:vpConnection | 0..1 | optional; when present, `ejp:VPDiscoverable` is the only valid value |
| dcat:theme | 1..* | mandatory, at least one |
| dcat:keyword | 1..* | mandatory, at least one |
| foaf:logo | 0..1 | optional |
| dcat:version | 0..1 | optional |
| dct:identifier | 0..1 | optional |
| dct:language | 1..1 | mandatory, exactly one |
| dct:license | 1..1 | mandatory, exactly one |
| dct:accessRights | 0..1 | optional |
| dct:publisher → OrgShape | 1..1 | mandatory, exactly one |
| dcat:contactPoint → AgentShape | 1..1 | mandatory, exactly one |
| odrl:hasPolicy | 0..1 | optional |
| dct:issued / dct:modified | 0..1 each | optional |

`OrgShape` (the `dct:publisher` target) additionally requires `foaf:name` (1..1), `dct:description` (1..1) and `dcat:landingPage` (1..1, mandatory). EJP-RD v1.0 has none of these sub-requirements.

### 1b. Distribution properties (`distribution.shacl`)

- **Mandatory:** dct:title (1..1), dct:license (1..1), dcat:accessURL (1..*), dct:format (1..1), dct:rights (1..1), dcat:byteSize (1..1).
- **Optional:** dct:description (0..1, as in Health-RI; the ERDERA Benchmarking Algorithm treats a Distribution without a description as an accepted special case), ejp:vpConnection (0..1, `VPDiscoverable` only), plus the rest of the DCAT 3 Distribution properties: dcat:downloadURL, dcat:mediaType, dcat:compressFormat, dcat:packageFormat, dct:conformsTo, dct:accessRights, odrl:hasPolicy, dcat:spatialResolutionInMeters, dcat:temporalResolution, dct:issued, dct:modified.
- `dcat:accessService` is not in the shape. The script links Distribution to the "ERDERA Dataset Data Service" as an FDP child relation via `dcat:accessService`, so the FDP manages that link itself.

---

## 2. FDPs configured before the 2026-12-01 script fix

Until 2026-12-01, `do_erdera_configuration.rb` installed neither `distribution.shacl` nor `catalog.shacl`. On an ERDERA FDP configured before then:

- Distributions are validated against the **stock FDP Distribution schema** (accessURL 0..1, downloadURL 0..1, mediaType 1..1 as a literal, format/byteSize optional), **plus the full ERDERA Resource shape** through the stock Resource parent. So every Distribution must have theme, keyword, language, publisher and contactPoint, and neither URL is required.
- Catalog uses the stock Catalog schema, without the optional `foaf:homePage`. This difference is minor.

The configuration script is meant to run only once per FDP, so the fix reaches **new installs only**. Existing ERDERA FDPs need their Distribution and Catalog schemas updated separately (§5, item 6). This description comes from reading the FDP source (`Migration_0012_MetadataSchemas`: every stock schema except Resource extends Resource). It should be confirmed by checking a running ERDERA FDP's Distribution schema in the admin UI.

---

## 3. Summary of differences (36 EJP-RD v1.0 rows, 4–39)

| Category | Rows | Count |
|---|---|---|
| Same | 4, 6, 8, 11, 12, 14–18, 23, 28, 32, 36 | 14 |
| Same cardinality; ERDERA range is stricter (publisher → OrgShape) | 10, 38 | 2 |
| ERDERA stricter | 5, 7, 20, 24, 27, 33 | 6 |
| ERDERA looser | 34, 35 | 2 |
| Predicate changed, and ERDERA looser | 9, 37 | 2 |
| Predicate changed or replaced | 19, 22 | 2 |
| Access/download URL semantics changed | 25, 26 | 2 |
| Not in ERDERA SHACL | 13, 21, 29, 30, 31, 39 | 6 |

In SHACL, a property that is absent from a shape is still *accepted* in the data; the FDP's editing form just won't offer the field. So "not in ERDERA SHACL" matters most where EJP-RD v1.0 makes the property **mandatory** (rows 13 and 39).

### 3a. ERDERA stricter

| Row | Class | Property | EJP-RD v1.0 | ERDERA |
|---|---|---|---|---|
| 5 | dcat:Dataset | dct:description | 0..* | **1..1** |
| 7 | dcat:Dataset | dcat:keyword | 0..* | **1..\*** |
| 20 | foaf:Organisation | dct:description | 0..* | **1..1** |
| 24 | dcat:Distribution | dct:description | 0..* | **0..1** (max only) |
| 27 | dcat:Distribution | dcat:mediaType | 0..* (string) | **0..1 (IRI)** |
| 33 | dcat:DataService | dct:description | 0..* | **1..1** |

On the Resource shape, the `# updated to mandatory` comment on `dct:description` shows that making it mandatory was deliberate. Nothing in the code says whether the `maxCount 1` was. **This matters for the transition:** HealthDCAT-AP R7 allows `dct:description` 1..* (and `dct:title` 1..*), for example one value per language. ERDERA's `maxCount 1` would reject an R7-conformant record with several descriptions or titles.

### 3b. ERDERA looser

| Row | Class | Property | EJP-RD v1.0 | ERDERA |
|---|---|---|---|---|
| 34 | dcat:DataService | dcat:endpointURL | **1** | 0..1 |
| 35 | dcat:DataService | dcat:servesDataset | **1** | 0..1 (explicit `sh:minCount 0`) |
| 9, 37 | dcat:Dataset, dcat:DataService | dct:hasVersion → dcat:version | **1** | 0..1 |

There is no evidence either way on whether these were intended.

### 3c. Predicate changes

| Row | Class | EJP-RD v1.0 | ERDERA | Cardinality |
|---|---|---|---|---|
| 9, 37 | Dataset, DataService | `dct:hasVersion` | `dcat:version` (DCAT 3) | 1 → 0..1 |
| 19 | foaf:Organisation | `dct:title` | `foaf:name` | 1..1 both |
| 22 | foaf:Organisation | `foaf:page` | nearest equivalent: `dcat:landingPage` (different predicate) | 1 → 1..1 |

### 3d. In EJP-RD v1.0 but not in ERDERA SHACL

| Row | Class | Property | EJP-RD v1.0 cardinality | Note |
|---|---|---|---|---|
| 13 | dcat:Dataset | `sio:SIO_000001` (related EJP resource) | **1** | no equivalent in ERDERA |
| 21 | foaf:Organisation | `dct:spatial` (location) | 0..* | |
| 29 | dcat:Distribution | `dct:hasVersion` | 1 | DCAT 3 lists no version property on Distribution |
| 30 | dcat:Distribution | `dct:publisher` | 1 | DCAT 3 does not define publisher on Distribution |
| 31 | dcat:Distribution | `dct:isPartOf` | 0..* | the FDP writes the child→parent link itself |
| 39 | dcat:DataService | `dct:conformsTo` | **1** | exists only commented out in `resource.shacl` |

### 3e. Distribution access/download URLs

EJP-RD v1.0 treats `accessURL` and `downloadURL` as alternatives ("choice"). ERDERA makes `accessURL` mandatory (1..*) and `downloadURL` an optional extra, which is the DCAT-AP pattern.

### 3f. ERDERA additions with no EJP-RD v1.0 counterpart

These are outside the 36 rows above, but worth knowing. ERDERA makes `dcat:landingPage` mandatory on Organisations (§1a), and makes `dct:format`, `dct:rights` and `dcat:byteSize` mandatory on every Distribution (§1b). EJP-RD v1.0 has none of these.

---

## 4. Not in scope here, but relevant context

Several `dataset.shacl` additions (`healthdcatap:healthCategory`, `dct:spatial`, `dpv:hasPersonalData`, `healthdcatap:healthTheme`, each with a fixed `sh:hasValue`) already implement HealthDCAT-AP R7 "ADD" rows that appear later in the mapping CSV (beyond row 39). They have no EJP-RD v1.0 counterpart, but they are useful forward coverage for the HealthDCAT-AP transition work.

**Correction (2026-12-02):** `healthCategory` and `healthTheme` do **not** yet implement the R7 properties. `dataset.shacl` binds `healthdcatap:` to `http://data.europa.eu/healthdcat-ap#`, whereas HealthDCAT-AP R7 (and Health-RI) use `http://healthdataportal.eu/ns/health#`. See §4.1 of `ERDERA_vs_HealthRI_report.md`. This was fixed for new installs the same day. The health properties are now optional on Dataset (not all ERDERA datasets are health data) and mandatory on Biobank and Patient Registry, which now extend Dataset.

---

## 5. Questions to settle before the HealthDCAT-AP transition work

1. **Which differences are intended?** Go through §3a–§3d and mark each one as an intended ERDERA design choice or as drift to correct. Since EJP-RD v1.0 is a fixed release, the intended ERDERA model probably needs to be written down somewhere of its own. Where that should live, and who maintains it, is for you and your colleague to decide.
2. **The looser cases (§3b).** Should `dcat:endpointURL` and `dcat:servesDataset` be mandatory again on Data Services?
3. **Missing mandatory properties (§3d).** `sio:SIO_000001` and `dct:conformsTo` are both mandatory in EJP-RD v1.0. Are they still wanted?
4. **Single-valued title/description (§3a).** Should `maxCount 1` be relaxed ahead of HealthDCAT-AP R7's 1..*?
5. **Mandatory Distribution fields (§3f).** Should every Distribution really require `dct:format`, `dct:rights` and `dcat:byteSize`? For example, a Distribution whose accessURL is a Health Data Access Body landing page may have no meaningful byte size.
6. **Existing ERDERA FDPs (§2).** Decide how already-configured FDPs get the new Distribution and Catalog schemas, for example a small one-off update script. Distribution records created under the old schema may then fail validation against the new one (for example, no accessURL).
7. **Check the v1.0 transcription.** Spot-check columns 1–5 of the mapping CSV against the EJP-RD v1.0 ShEx source before relying on this report.
8. **Then compare ERDERA directly with the target profile.** The target is the **Health-RI metadata schema**. Once 1–5 are settled, compare the ERDERA SHACL directly with the Health-RI SHACL (and with the HealthDCAT-AP R7 columns of the mapping CSV where useful), rather than going through EJP-RD v1.0. This report has not yet looked at the Health-RI schema itself.

---

*First generated 2026-09-24. Revised 2026-12-01: the comparison is reframed as ERDERA SHACL vs. the EJP-RD v1.0 ShEx specification, not as "documentation drift". Two errors are corrected: Distribution had been treated as not inheriting Resource, and an inherited `dct:description` 1..1 had been described as exceeding HealthDCAT-AP R7's 1..*. The report now reflects the configuration-script fix that installs `distribution.shacl` (without a Resource parent) and `catalog.shacl`. Mark Wilkinson spotted the ambiguous use of "the documentation" that led to this revision, and specified the new Distribution shape's mandatory and optional properties.*
