# DataService: 15 healthy entries

All 15 are **EJPRD-wp13**. (FDP *roots*, which the Index also files under `DataService` because they additionally carry `dcat:DataService`, are analysed in [FAIRDataPoint.md](FAIRDataPoint.md); 6 more entries with dead endpoints were excluded as unhealthy.)
Type set: `dcat:DataService` + `dcat:Resource`.
Full counts: [data/predicate_matrix.csv](data/predicate_matrix.csv) (filter `class = DataService`).

With a single publisher family there is no cross-family comparison to make; the variation is **between two generations** of records inside EJPRD-wp13.

## Two generations

| | Bulk-populated ×13 | Hand-made ×2 |
|---|---|---|
| Entries | "Accessing: …" (BridgeDb, BridgeDbR, Graphviz, ODAMNet, cytargetlinker.github.io, linksetCreator, Web Services, + 6 whose title is just `"Accessing: "`) | "Beacon @ RD-Connect", "Metabolights API" |
| `metadataIssued` | 2023-05-22 (all 13, within about 11 minutes) | Metabolights 2022-12-14 · Beacon 2024-06-21 |
| `conformsTo` | `55a581ed-…` "Dataservice Profile" | Beacon: `6b95ab95-…` "**DataService2** Profile"; Metabolights: `55a581ed-…` |
| `dct:creator` → `https://www.ejprarediseases.org/` | ✓ | – |
| `dct:identifier` (IRI = the entry's own URI) | ✓ | – |
| `dct:issued/modified` | ✓, **no timezone** (`2023-05-22T16:15:48.760`) | – |
| legacy `rdf.biosemantics.org/ontologies/fdp-o#issued/modified` | ✓ | – |
| `dcat:accessService` → blank node typed `dcat:dataService` with `dcat:endpointURL` | ✓ | – |
| `dcat:endpointDescription`, `dcat:servesDataset` | – | Metabolights |
| `dcat:theme`/`dct:type` = `ejprd:VPBeacon2_catalog`, `ejprd:personalData` | – | Beacon |

## Core (15/15 unless noted)
`dct:title`, `rdfs:label`, `ejprd:vpConnection`, `fdpo:metadataIssued/Modified`, `dcat:endpointURL`, `dct:conformsTo`, `dct:accessRights`, `fdpo:metadataIdentifier`, `sio:SIO_000628`, `dct:hasPart`, `dct:isPartOf`, `dct:language`, `dct:license`, `dct:publisher`, `dct:hasVersion`; `dct:description` 14; `dcat:landingPage` 14.
Absent from the whole class: `dcat:keyword`/`dct:keyword`, `dcat:contactPoint`, `foaf:logo`, `dcat:mediaType`. A DataService here is described very sparsely compared to a Dataset.

## Differences and oddities

1. **`dcat:accessService` is on the wrong class.** In DCAT, `accessService` relates a *Distribution* to a DataService. Here (13 entries) it sits on the DataService itself and points to a blank node whose `rdf:type` is **`dcat:dataService`**, lower-case *d*, which is not a DCAT class (the real one is `dcat:DataService`). The blank node only repeats `dcat:endpointURL`. Almost certainly an authoring-template artefact.
2. **Unfilled template text.** 6 titles are literally `"Accessing: "` and descriptions read `"Access to  is made available through the…"`; one title contains embedded newlines and indentation (`"Accessing: \n      linksetCreator\n    "`).
3. **Legacy fdp-o namespace** `http://rdf.biosemantics.org/ontologies/fdp-o#issued/#modified` (13) as well as `fdpo:` and `dct:` for the same facts: three predicates for "created" and three for "modified" on the same node.
4. **`dct:isPartOf`**: 14 → a Catalog; 1 → a **Distribution** (Metabolights API, the only DataService that is part of a Distribution).
5. **Licence**: rdflicense `cc-by-nc-nd3.0` ×10 · GitHub `…/LICENSE` blob URLs ×3 (the tool's own licence, not a licence IRI) · SPDX Apache-2.0 ×1 · CC BY 4.0 (no slash) ×1.
6. **`dct:hasVersion`** values are free text (`1.0`, `v2.0.0-draft.4`).
7. **`dcat:endpointDescription`** is an IRI for Beacon (a raw GitHub URL to the Beacon framework's OpenAPI) and a literal for Metabolights.
8. **`dct:publisher`**: blank-node `foaf:Agent` ×15 (all).

## Preliminary harmonization read
- *Non-destructive:* ignore/drop the legacy fdp-o pair and the duplicate-semantics `dcat:accessService` blank nodes (info is a copy of `endpointURL`); accept both `DataService` profiles.
- *Fix the template:* the `dcat:dataService` typo; the blank titles. Both are data-level, not schema-level.
- *Decision:* is "DataService2 Profile" (Beacon) the intended direction, and what does it add to the other profile?
