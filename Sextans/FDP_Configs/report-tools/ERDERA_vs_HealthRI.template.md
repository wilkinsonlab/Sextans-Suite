# The ERDERA metadata schema vs. Health-RI v2.1.0

**What this compares:** the metadata schema that ERDERA FAIR Data Points use today, with the Health-RI Core metadata schema v2.1.0. Health-RI is much closer to HealthDCAT-AP than ERDERA is, which makes it a good intermediate target on the way to HealthDCAT-AP.

- **ERDERA**: the SHACL shapes installed by the ERDERA configuration script (`ERDERA_Base/Schemas/`), as of {{DATE}}. These are what a newly configured ERDERA FDP enforces. FDPs set up earlier use older shapes (see §6).
- **Health-RI v2.1.0**: the FAIR Data Point SHACL bundles of the Health-RI Core metadata schema and their FDP wiring (`HealthRI/`, upstream commit `c61ccb2`).

Each record type is compared with the shapes the FDP applies to it, including those of its parent schemas. For example, an ERDERA Biobank record is checked against the Biobank, Dataset and Resource shapes. The tables in §5 are generated from the SHACL files themselves; the same rows are in `ERDERA_vs_HealthRI_comparison.csv`.

---

## 1. Bottom line

- **The two schemas do not conflict.** For every record type, a record can satisfy ERDERA and Health-RI at the same time: no cardinality, value type or value list of one rules out what the other requires.
- **An ERDERA record is not yet a complete Health-RI record.** Health-RI requires {{GAP_COUNT}} pieces of information that ERDERA's forms do not ask for, or leave optional (§3). Four are for Datasets (among them the applicable legislation and a creator), four are for Data Services (mostly endpoint details), and three are emails and an identifier for publishers and contact points.
- **Everything ERDERA adds stays valid under Health-RI.** Health-RI's shapes are open, so ERDERA's extra properties, including the Virtual Platform flag (`ejp:vpConnection`), do not make a record invalid.
- **One deliberate difference:** ERDERA allows several access URLs (and download URLs) on a Distribution, as a fail-over; Health-RI allows one. A Distribution that uses more than one fails Health-RI.
- **A few points remain open** (§4), chiefly the values used for access rights.

## 2. How the record types correspond

| ERDERA record type | Health-RI equivalent | Notes |
|---|---|---|
| Catalog | Catalog | |
| Dataset | Dataset | |
| Biobank, Patient Registry | Dataset | ERDERA types these records as both their own class (`ejp:Biobank`, `ejp:PatientRegistry`) and `dcat:Dataset`, so Health-RI's Dataset rules apply to them. They carry extra mandatory health properties (§5.3). |
| Guideline | none | An ERDERA-only record type (a `dcat:Resource`, not a Dataset); Health-RI's rules do not apply to it. |
| Data Service | Data Service | In both, the Data Service hangs under a Distribution (`dcat:accessService`). |
| Distribution | Distribution | In both, Distribution is not a `dcat:Resource`. |
| Publisher (organisation) | Agent | The value of `dct:publisher`; in Health-RI also of `dct:creator`. |
| Contact point | Kind (vCard) | The value of `dcat:contactPoint`. |

## 3. What Health-RI requires that ERDERA does not ask for

An ERDERA record lacking any of these fails Health-RI validation.

{{GAP_TABLE}}

If the publisher and contact point are the same for most records of one FDP, as seems likely, these details could be collected once per FDP rather than for every record.

## 4. Points to note, and open decisions

1. **Access rights (Dataset): different kind of value.** Health-RI requires one of three EU access-right terms: PUBLIC, RESTRICTED or NON_PUBLIC. ERDERA's form asks for an access-rights *document* and suggests the EJP licence URL, which Health-RI rejects. *Open: whether to restrict ERDERA's field to the same three terms.*
2. **Dates need a timezone.** Health-RI requires `dct:issued` and `dct:modified` to be full timestamps with a timezone (e.g. `2026-12-17T10:00:00Z`). ERDERA's shapes accept a timestamp without one. What the FDP's date picker actually stores has not been checked.
3. **Health Category is from HealthDCAT-AP, not Health-RI.** ERDERA offers `healthdcatap:healthCategory` (the 17 EHDS Art. 51 categories) because HealthDCAT-AP requires it; Health-RI v2.1.0 does not have it yet.
4. **One value vs. one per language.** For titles and descriptions, ERDERA allows one value; Health-RI allows one per language. A single-language record satisfies both.

Resolved on {{DATE}}: the schema now uses only terms (properties, classes and values) that exist in their vocabularies. The Catalog homepage is `foaf:homepage` (it was `foaf:homePage`, which FOAF does not define), the publishing organisation's web address is `foaf:homepage` (it was `dcat:landingPage`, which DCAT defines for catalogued resources, not organisations), the contact point is a `vcard:Kind` (it was `vcard:Agent`, which vCard defines as a relationship type), and its web address is `vcard:hasURL` (it was the legacy `vcard:url`), all as in Health-RI. Biobanks and Patient Registries must have personal data `pd:Health` (`https://w3id.org/dpv/pd#Health`, from DPV's personal-data extension); it was `dpv:HealthData`, which DPV does not define. A Data Service must also have a type (`dct:type`), because the Virtual Platform lists only Data Services that have one. The Virtual Platform's queries can accept the old names while existing FDPs are updated.

## 5. Property-by-property comparison

How to read the tables:

- **ERDERA** and **Health-RI**: how many values each requires (`1..1` exactly one, `0..1` optional, `1..*` at least one, `—` not used).
- **Status**: **Aligned**, a record can satisfy both as it stands; **Health-RI requires**, see §3; **Difference**, ERDERA allows more values than Health-RI (§1); **ERDERA only**, an ERDERA extension, valid under Health-RI.
- Properties that only Health-RI has, and that are optional there, are listed below each table: ERDERA forms do not offer them, and nothing needs to be done about them.
- Prefixes: `dcat:`, `dct:` (Dublin Core terms), `foaf:`, `vcard:` as usual; `ejp:` = `https://w3id.org/ejp-rd/vocabulary#`; `healthdcatap:` = `http://healthdataportal.eu/ns/health#`; `dcatap:` = `http://data.europa.eu/r5r/`; `hri:` = `https://w3id.org/health-ri/metadata-vocabulary#`; `dpv:` = `https://w3id.org/dpv#`; `pd:` = `https://w3id.org/dpv/pd#` (DPV personal data); `hc:` = the EHDS health categories (`https://hdeu-dcat.data.health.europa.eu/resource/authority/healthcategories/`).

{{PROPERTY_TABLES}}

## 6. FDPs set up before December 2026

Existing ERDERA FDPs use older versions of these shapes. Among other things:

- their health category and health theme use the wrong namespace, so HealthDCAT-AP consumers do not recognise them;
- their Catalogs use `foaf:homePage` (not a FOAF term), and their publishers' web addresses use `dcat:landingPage`;
- their contact points are typed `vcard:Agent` and use `vcard:url`;
- their Biobanks and Patient Registries use `dpv:HealthData`.

Nothing changes in a stored record when a schema changes: the FDP checks a record only when it is saved. Existing FDPs will be brought up to date site by site, by replacing their schemas and then updating each record. The earlier version of this report, which estimated that migration work, is in the repository history (commit `20c2d06`).

## 7. Limits of this comparison

1. It compares the rules in the two sets of shapes; it does not validate real records. Validating a few sample records against both would confirm it.
2. Health-RI's separate `ValidationShape/` files were not used; they may be stricter than its FDP bundles.
3. Health-RI states that its bundles target the FDP reference implementation 1.16; compatibility with the FDP version ERDERA runs has not been checked.

---

*Generated {{DATE}} by `report-tools/build_erdera_vs_healthri_report.py` from `ERDERA_Base/Schemas/*.shacl` and Health-RI v2.1.0 (`HealthRI/`). Mark Wilkinson set the direction: Health-RI as the intermediate target on the way to HealthDCAT-AP. He decided that Biobank and Patient Registry extend Dataset and carry the health properties as mandatory, since not all ERDERA datasets are health data; that Distributions may keep more than one access URL as a fail-over; that a Distribution description is optional; that the Catalog links Biobanks and Patient Registries with `dcat:dataset`; that the schema uses only real property names (`foaf:homepage`, `vcard:hasURL`) records a publisher's web address as `foaf:homepage` and types the contact point as `vcard:Kind`, with the Virtual Platform's queries tolerating old names during migration, and that a Data Service needs a type, after checking the Virtual Platform's queries; and that this report should describe the current schema rather than the migration of existing FDPs.*
