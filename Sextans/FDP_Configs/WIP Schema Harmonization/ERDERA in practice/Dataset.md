# Dataset: 33 healthy entries

EJPRD-wp13 24 · EATRIS 4 · SIMPATHIC 2 · EURO-NMD 1 · ePROVIDE 1 · WikiPathways 1.
Type set: `dcat:Dataset` + `dcat:Resource` (ePROVIDE adds `ldp:BasicContainer`).
Full counts: [data/predicate_matrix.csv](data/predicate_matrix.csv) (filter `class = Dataset`).

## Core

| Predicate | n/33 | Who is missing |
|---|---:|---|
| `dct:title`, `ejprd:vpConnection` | 33 | – |
| `dct:description`, `dct:language`, `dct:license`, `dct:publisher`, `dct:hasPart`, `dcat:theme`, `fdpo:metadataIdentifier`, `fdpo:metadataIssued`, `fdpo:metadataModified` | 32 | WikiPathways |
| `rdfs:label`, `dct:accessRights`, `dct:conformsTo`, `dct:isPartOf` | 31 | ePROVIDE, WikiPathways |
| `sio:SIO_000628` (FAIR-metrics link) | 30 | EURO-NMD, ePROVIDE, WikiPathways |
| `dct:hasVersion` | 26 | see "version" below |
| `dcat:distribution` | 22 | see "no distribution" below |
| `dcat:contactPoint` | 19 | EJPRD ×13, WikiPathways |
| `dcat:landingPage` | 17 | |
| `foaf:logo` | 13 | |
| `ejprd:personalData` | 8 | |

Taking the 12 predicates in the first four rows above as "the core": **EJPRD-wp13, SIMPATHIC and EATRIS Datasets are missing none of them**; EURO-NMD lacks only the metrics link; ePROVIDE lacks 5 and WikiPathways lacks all 12 (it has only title, `vpConnection` and distributions).

## Differences

### 1. Competing predicates

| Concept | Variants (n) | Detail |
|---|---|---|
| Version | `dct:hasVersion` **26** (EJPRD ×24, SIMPATHIC, EURO-NMD) · `dcat:version` **6** (EATRIS ×4, EJPRD, SIMPATHIC) · none **2** | 1 uses both. **EATRIS uses only `dcat:version`.** |
| Keywords | `dcat:keyword` only **19** · `dct:keyword` only **8** · both **4** · neither **2** | EJPRD mostly `dcat:`, SIMPATHIC and EATRIS only `dct:` |
| VP flag namespace | modern `https://w3id.org/ejp-rd/vocabulary#vpConnection` **33** · legacy `http://purl.org/ejp-rd/vocabulary/vpConnection` **13** | all 13 legacy are EJPRD, and **all also carry the modern triple** (duplicated, not migrated) |
| `personalData` | modern namespace **8** (EATRIS ×4, SIMPATHIC ×2, EJPRD ×2) · legacy namespace **2** (EuRREB Core Registry, STARTER) | different Datasets: a given Dataset uses one or the other |
| Identifier | plain-literal `dct:identifier` on **2** (EJPRD, SIMPATHIC) | on top of the usual `fdpo:metadataIdentifier` node |
| Dates | `fdpo:metadataIssued/Modified` on 32 (microsecond precision, except ePROVIDE: whole seconds) · `dct:issued/modified` on **12** (EJPRD ×7, EATRIS ×4, ePROVIDE) | all Dataset `dct:` dates are `xsd:dateTime` to the second (`…SSZ`), no fraction |

### 2. Object shapes
- **`dct:publisher`** (32): blank-node `foaf:Agent`/`foaf:Organization` ×25; an IRI ×7, of which **5 are ORCID iDs** (a *person* as publisher, with `foaf:name`) and **2 are `file:///home/runner/work/ejprd-wp13-metadata/…/fdp-populator/scripts/…` IRIs**: a relative-IRI-resolution leak from the GitHub-Actions populator (publisher "NCBI", Huntington mRNA / transcriptomics). The leak also appears as `dct:hasPart`.
- **`dcat:contactPoint`** (19): blank node ×14 (`vcard:Agent`+`vcard:url`, or `vcard:Organization`+`vcard:fn`), named-IRI node ×5 (EATRIS ×4 whose IRI *is* the IMT home page; SIMPATHIC ×1).
- **`dct:conformsTo`**: default Dataset profile `…/profile/2f08228e-…` ×31; the `FDPP test dataset` points to `http://example.org/schema`.
- **`dct:accessRights`** (31): a local `#accessRights` `dct:RightsStatement` node ×29 (24 "This resource has no access restriction", 5 "Contact the owner/curator of this resource…"); an **external IRI ×2** (an EATRIS disclaimer page, and the FDPP test dataset's `http://example.org/accessRights`); 2 Datasets (WikiPathways, ePROVIDE) have none.

### 3. Value-level
- **Language**: `http://id.loc.gov/vocabulary/iso639-1/en` ×24 · `https://…/en.html` ×5 (EATRIS ×4, EJPRD ×1) · `https://…/en` ×2 · `https://…/iso639-2/eng` ×1 (SIMPATHIC).
- **Licence**: rdflicense `cc-by-nc-nd3.0` ×17 · CC BY 4.0 `…/by/4.0/` ×4 and `…/by/4.0` ×3 · CC BY-NC 4.0 ×4 · CC BY-NC-ND 4.0 ×4 (EATRIS). Slash/no-slash variants are *different IRIs*.
- **Themes**: 290 `dcat:theme` triples. Ontologies reached via OBO PURLs (NCIT, MONDO, DOID, …), `identifiers.org` (EURO-NMD: NCIT, SIO), BioPortal PURLs (EJPRD ×16), Orphanet ORDO (EJPRD ×48, SIMPATHIC ×19), EDAM, and `hpscreg.eu` cell-line IRIs (SIMPATHIC ×46). The same ontology is reached through different IRI styles depending on the family.

### 4. Structural
- **11 of 33 Datasets have no `dcat:distribution`**: EJPRD ×6 (e.g. both "Epithelial-mesenchymal plasticity…", "IBM Sample Information", "IBM Whole Exome Sequencing", STARTER, "European Rare Kidney Disease Registry"), EATRIS ×4 (the IMT Browser / Collections / Services / Use Cases web-app resources), SIMPATHIC ×1 (the Harmonized SKG graph).
- **ePROVIDE and WikiPathways Datasets have no `dct:isPartOf`** (they are not linked back to their Catalog).
- **FDPP test dataset**: `example.org` values for `accessRights`, `conformsTo`, `landingPage`, themes, logo, contact URL, plus an `odrl:hasPolicy` (the only ODRL in the Index).

### 5. Family notes
- **WikiPathways** Dataset: only `title`, `vpConnection`, `dcat:distribution` (×4). Nothing else.
- **ePROVIDE**: has description, licence, language, publisher, themes, keywords, contact, logo and landing page, but no label, `conformsTo`, `accessRights`, `isPartOf` or metrics node; `ldp:contains` + `ldp:BasicContainer`.
- **EURO-NMD**: full default shape and **41** `dcat:theme` triples (`identifiers.org`); `dct:isPartOf` points to the Freiburg FDP's catalog, not to the Codeberg copy the entry is registered under.
- **EATRIS**: complete default shape *plus* `dcat:version`, `dct:issued/modified`, `personalData`, contact node named by IRI; `language` as `…/en.html`.

## Preliminary harmonization read
- *Non-destructive:* alias `dct:hasVersion ⇔ dcat:version`, `dcat:keyword ⇔ dct:keyword`; drop legacy `purl.org/ejp-rd` namespace triples (all 13 already duplicated by the modern one, so removal is lossless); normalise language/licence IRIs by rule.
- *Decision needed:* `dct:publisher` as a person IRI (ORCID) vs an organisation node; whether a Dataset *may* lack distributions (11 do).
- *Cleanup:* the two `file:///…` IRIs; test data in a production index.
