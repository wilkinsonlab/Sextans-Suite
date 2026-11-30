# FAIRDataPoint (FDP roots): 8 healthy entries

One per host family: EJPRD-wp13, SIMPATHIC, EATRIS, EGA, ciroco, EURO-NMD, ePROVIDE, WikiPathways.
Selected by `rdf:type fdp-o:FAIRDataPoint` (or the misspelt `fdp-o:FairDataPoint`). Only 8 samples, so this class is best read as a side-by-side table rather than percentages.
Full counts: [data/predicate_matrix.csv](data/predicate_matrix.csv) (filter `class = FAIRDataPoint`).

> **Index typing is inconsistent for FDP roots.** The Index's own `type` field files **6 of these 8 under `DataService`** (because they also declare `dcat:DataService`) and the other 2 (EURO-NMD, ePROVIDE) under `FAIRDataPoint`. Anything that filters the Index by `type = FAIRDataPoint` finds 2 of 8 live-ish FDPs.

## Side by side

| | EJPRD-wp13 | SIMPATHIC | EATRIS | EGA | ciroco | EURO-NMD | ePROVIDE | WikiPathways |
|---|---|---|---|---|---|---|---|---|
| Hosting | live FDP | live | live | live | live | static copy | static ("document-based") | static |
| `rdf:type` set | DS, Res, **FDP**, MS | DS, Res, FDP, MS | DS, Res, FDP, MS | DS, Res, FDP, MS | DS, Res, FDP, MS | Res, FDP, MS (**no** `dcat:DataService`) | Res, FDP, MS, **`ldp:BasicContainer`** | DS, Res, **`fdp-o:FairDataPoint`** (case), MS |
| Index `type` | DataService | DataService | DataService | DataService | DataService | FAIRDataPoint | FAIRDataPoint | DataService |
| `fdpo:fdpSoftwareVersion` | v1.16.2 **and** v1.15.0 (two values) | v1.16.2 | v1.16.2 | v1.17.6 | v1.17.1 | v1.13.1 | – | – |
| `dct:conformsTo` | FDP Profile `77aaad6a-…` | ✓ same | ✓ | ✓ | ✓ | ✓ | – | **legacy** `https://www.purl.org/fairtools/fdp/schema/0.1/fdpMetadata` + a blank node |
| `fdpo:conformsToFdpSpec` | – | – | – | – | – | – | `https://w3id.org/fdp/fdp-o/1.2` | – |
| `dcat:endpointURL` | ✓ | ✓ | ✓ | ✓ | ✓ | – | ✓ (the `.ttl` file) | – |
| `fdpo:metadataCatalog` (n) | 15 | 3 | 1 | 1 | **0** | 1 | 1 | 1 |
| version | `dct:hasVersion` 1.0 | `dct:hasVersion` `"1.0"^^xsd:float` | **both** `hasVersion` 1.0 and `dcat:version` 1.0.0 | `dcat:version` 1.0 | `dcat:version` `"1.0"^^xsd:float` | `hasVersion` 1.0 | – | `hasVersion` `20260810` (a release date) |
| `re3data:repositoryIdentifier` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | – | – |
| `fdpo:metadataIdentifier` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ (external IRI) | – |
| `dct:accessRights` | ✓ | ✓ | ✓ | ✓ (external IRI) | ✓ | ✓ | – | ✓ |
| `rdfs:label` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| `sio:SIO_000628` metrics | ✓ | ✓ | ✓ | ✓ | – | – | – | – |
| `dct:license` | **Wikidata entity** | rdflicense nd3.0 | rdflicense nd3.0 | `https://ega-archive.org/dacs` | rdflicense nd3.0 | rdflicense nd3.0 | CC BY 4.0 | CC0 1.0 |
| `dct:publisher` node | IRI node, `foaf:Agent`, name only | IRI node, `foaf:Agent`+`foaf:Organization`, name+logo | IRI node `#publisher`, `foaf:Agent`, name+logo | IRI node, **`foaf:Organization`, name+description+landingPage+logo** | IRI node, `foaf:Agent`, name only | blank node, `foaf:Agent`+`foaf:Organization`, name only | blank node, `foaf:Organization`, name+`foaf:homepage`+logo | IRI node, `foaf:Agent`, `dct:title`+name+`foaf:page` |
| other | | | `fdpo:startDate` ×1 | `dcat:keyword` | | | `ldp:contains`, `dcat:keyword` | `dct:issued/modified` (dateTime), `dct:keyword` |

DS = `dcat:DataService`, Res = `dcat:Resource`, FDP = `fdp-o:FAIRDataPoint`, MS = `fdp-o:MetadataService`.
(Publisher-node detail across all classes is in [HelperNodes.md](HelperNodes.md). EGA's root is the only FDP whose publisher has the shape ERDERA Base asks for: see [Comparison with ERDERA Base](Comparison-with-ERDERA-Base.md).)

## What is shared by all 8
`dct:title`, `dct:description`, `dct:hasPart`, `dct:language`, `dct:license`, `dct:publisher`, `ejprd:vpConnection`, `fdpo:metadataIssued/Modified`.

## Differences worth noting
1. **Three generations of "conformsTo".** The six live FDPs point at the FDP Profile `77aaad6a-…` (identical UUID on each host); WikiPathways points at the pre-`fdp-o` spec URL `purl.org/fairtools/fdp/schema/0.1/fdpMetadata`; ePROVIDE instead states `fdpo:conformsToFdpSpec <fdp-o/1.2>`, a different predicate for a related idea (spec, not profile).
2. **Capitalisation:** `fdp-o:FairDataPoint` (WikiPathways) ≠ `fdp-o:FAIRDataPoint`. A SPARQL/SHACL rule on the correct IRI silently misses WikiPathways.
3. **Version**: `dct:hasVersion`, `dcat:version`, both (EATRIS: `1.0` and `1.0.0`), or neither; values `1.0` string, `"1.0"^^xsd:float` (SIMPATHIC, ciroco), `1.0.0`, `20260810`. A float datatype cannot represent a semantic version like `1.0.0`, and ERDERA Base types `dcat:version` as a plain literal.
4. **A root with no catalogs** (ciroco: `metadataCatalog` = 0) is accepted and healthy; it advertises itself only.
5. **Software version** is a property of live FDPs only (`FDP:v1.13.1` … `v1.17.6`, i.e. five distinct versions across six FDPs). EJPRD-wp13 carries two simultaneously (it was upgraded in place and the old value stayed).
6. **`dcat:endpointURL`** is absent from the two static copies that cannot be queried at that URL (EURO-NMD, WikiPathways) but present for ePROVIDE, where it points at the static `.ttl`.
7. **Licence:** the EJPRD-wp13 root uses a `wikidata.org/entity/…` IRI, no one else does.

## Preliminary harmonization read
- *Non-destructive:* type every FDP root as both `fdp-o:FAIRDataPoint` and `dcat:DataService`; map `FairDataPoint → FAIRDataPoint`; accept `dcat:version` alongside `dct:hasVersion`.
- *Decision:* whether `fdpo:conformsToFdpSpec` (ePROVIDE) should be recognised as an alternative to the profile `conformsTo`; whether the Index should classify by the presence of `fdp-o:FAIRDataPoint` rather than `dcat:DataService`.
- *Optional vs required:* `metadataCatalog` (0 is valid), `endpointURL`, `fdpSoftwareVersion` (static copies lack them).
