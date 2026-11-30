# PatientRegistry: 1 healthy entry

**ERKReg** (EJPRD-wp13, ERKNet), `…/wp13/patientRegistry/c602ee9d-…`. One sample, so this is a description, not a comparison.
Types: `dcat:Resource` + `ejp:PatientRegistry` and **nothing else**: not `dcat:Dataset`, not `dcat:Catalog`.
Profile: `e189ece9-…` ("PatientRegistry Profile"), unique to this class.

## What it has
Everything in the Resource core: `title`, `description`, `rdfs:label`, `language`, `license`, `publisher` (blank-node `foaf:Agent`, name+logo), `contactPoint` (`vcard:Agent`+`vcard:url`), `landingPage`, `foaf:logo`, `accessRights`/`metadataIdentifier` nodes, `hasPart`, `isPartOf` (→ the "ERKNet catalog"), `hasVersion`, `fdpo:metadataIssued/Modified`, `ejprd:personalData true`, 5 `dcat:theme` IRIs (ORDO ×2, FMA, OMIT, EFO), and the FAIR-metrics links.

Class-specific:
- **`ejp:populationCoverage`** → blank node typed `sio:SIO_001166` with three `rdfs:label` literals: `"European"`, `"International"`, `"National"` (allowed values per ERDERA Base: National / International / Regional / European).
- **`foaf:page`** (registry-mission page).

## Differences vs the other classes
1. **No `ejprd:vpConnection`.** It is the only one of the 116 healthy entries without the VP flag, yet it is in the Index (the Index registers by URL, not by VP flag). It is therefore not "VP-discoverable" by the usual flag.
2. **Keywords duplicated** under both `dcat:keyword` and `dct:keyword` (identical values), like 5 other EJPRD resources.
3. **The same registry is described three times in one FDP**, with identical description/keywords/logo/contact/licence:

   | Resource | Class | Profile | `vpConnection` |
   |---|---|---|---|
   | "ERKNet catalog" | `dcat:Catalog` | Catalog | ✓ |
   | "European Rare Kidney Disease Registry" | `dcat:Dataset` (no distributions) | Dataset | ✓ |
   | "ERKReg" | `ejp:PatientRegistry` | PatientRegistry | – |

   Which of these is "the" registry record is ambiguous to a consumer; each carries its own `fdpo:metadataIdentifier`.
4. Because it is not a `dcat:Dataset`, it is **invisible to any query or shape that targets `dcat:Dataset`** (including the Dataset-specific constraints in ERDERA Base), and visible only through `dcat:Resource`/`ejp:PatientRegistry`.
5. Other registries in the Index (EuRREB Core Registry, e-REC, "Patient Registries" catalog from SIMPATHIC, EURO-NMD registry catalog) are modelled as Datasets/Catalogs, not as `ejp:PatientRegistry`. So the specialised class exists in one entry out of several registry-like resources.

## Preliminary harmonization read
- *Decision:* is `ejp:PatientRegistry` meant to be an *additional* type on a Dataset (so Dataset-targeting tools still see it), or a standalone Resource subtype as now?
- *Non-destructive:* add `vpConnection` (and decide whether registries are expected to be discoverable).
- *Cleanup:* the three overlapping records for ERKReg.
