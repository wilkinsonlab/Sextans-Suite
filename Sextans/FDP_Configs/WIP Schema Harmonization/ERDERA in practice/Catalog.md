# Catalog: 23 healthy entries

EJPRD-wp13 15 · SIMPATHIC 3 · WikiPathways 1 · EURO-NMD 1 · EATRIS 1 · EGA 1 · ePROVIDE 1.
Type set everywhere: `dcat:Catalog` + `dcat:Resource` (ePROVIDE adds `ldp:BasicContainer`).
Full counts: [data/predicate_matrix.csv](data/predicate_matrix.csv) (filter `class = Catalog`).

## Core (what nearly everyone has)

| Predicate | n/23 | Who is missing |
|---|---:|---|
| `dct:title`, `ejprd:vpConnection`, `fdpo:metadataIssued`, `fdpo:metadataModified` | 23 | – |
| `rdfs:label` | 22 | ePROVIDE |
| `dct:modified` | 22 | EURO-NMD |
| `dct:issued` | 22 | EURO-NMD |
| `dct:conformsTo` | 22 | ePROVIDE (WikiPathways has it, but as a blank node, see below) |
| `dct:isPartOf` | 22 | ePROVIDE |
| `dct:hasPart`, `dct:publisher` | 22 | WikiPathways |
| `dct:language`, `dct:license` | 22 | WikiPathways |
| `dct:accessRights` | 21 | ePROVIDE, WikiPathways |
| `fdpo:metadataIdentifier` | 21 | EURO-NMD, WikiPathways |
| `sio:SIO_000628` (FAIR-metrics link) | 20 | EURO-NMD, ePROVIDE, WikiPathways |
| `dct:description` | 19 | 3 EJPRD-wp13 ("EJP WP13 Data Services Catalog" ×3), WikiPathways |

## Differences

### 1. Competing predicates

| Concept | Variants (n) | Detail |
|---|---|---|
| Version | `dct:hasVersion` **16** (EJPRD ×15, EURO-NMD) · `dcat:version` **2** (EGA, EATRIS) · none **5** (SIMPATHIC ×3, ePROVIDE, WikiPathways) | not combined in any Catalog |
| Keywords | `dct:keyword` **5** (SIMPATHIC ×3, EJPRD ×1, EATRIS) · `dcat:keyword` **3** (ePROVIDE, EJPRD ×1, EGA) | 1 Catalog uses both |
| Themes | `dcat:themeTaxonomy` **14** (EJPRD ×12, SIMPATHIC, EATRIS) · `dcat:theme` **5** (EURO-NMD, ePROVIDE, EGA, EATRIS, EJPRD ×1) | EATRIS emits *both* with the same IRIs; EURO-NMD has 41 `dcat:theme` and no taxonomy |
| Creator | `dct:creator` → `https://www.ejprarediseases.org/` on 3 EJPRD | only those 3 |
| Home page | `foaf:homePage` on 8 (EJPRD ×4, EGA, EATRIS, SIMPATHIC, WikiPathways) | FOAF's own term is, as I recall, `foaf:homepage` (lower-case `p`); verify |
| Services | `dcat:service` on 5 EJPRD "service catalogs" | 17 link `dcat:dataset`, 5 link `dcat:service`, 2 link both; 3 link neither (SIMPATHIC "Analytical Tools" and "Patient Registries", EGA) |

### 2. Legacy artefacts (3 EJPRD "EJP WP13 Data Services Catalog" entries)
These three are visibly from an older generator: they alone carry the **legacy** `http://rdf.biosemantics.org/ontologies/fdp-o#issued`/`#modified` (in addition to `dct:` and `fdpo:` dates), a `dct:identifier` that is a plain **IRI** (not a `datacite:Identifier` node), and `dct:creator`.

### 3. Object shapes
- **`dct:publisher`**: blank-node `foaf:Agent` (EJPRD, with `foaf:name`), blank-node `foaf:Organization` (SIMPATHIC, ePROVIDE with `foaf:homepage`/`foaf:logo`, EGA), `foaf:Agent`+`foaf:Organization` (EURO-NMD), and a **literal string** `"_:3459d4ed…"` on EATRIS: the raw EATRIS Turtle has the same literal for `dct:publisher` *and* `dcat:contactPoint`, i.e. a blank-node serialization bug upstream, not an Index artefact.
- **`dcat:contactPoint`** (only 8/23): `vcard:Agent` with `vcard:url` (EJPRD, SIMPATHIC, EGA, EATRIS) vs `vcard:Organization` with `vcard:fn` (EURO-NMD, ePROVIDE).
- **`dct:conformsTo`**: host-local `…/profile/a0949e72-…` IRI (21) · blank node (WikiPathways) · absent (ePROVIDE).
- **`fdpo:metadataIdentifier`**: `#identifier` node in the same graph (20) · external IRI `…/eprovide_catalog.ttl` (ePROVIDE). EURO-NMD *defines* a `#identifier` `datacite:Identifier` node but never links it from the Catalog (dangling).
- **`dct:accessRights`**: local `#accessRights` `dct:RightsStatement` (19) · external IRI (EATRIS, EGA).

### 4. Value-level
- **Language**: `http://id.loc.gov/vocabulary/iso639-1/en` ×19 · `https://…/en` ×2 · `https://…/en.html` ×1 (EATRIS).
- **Licence** (7 distinct IRIs): rdflicense `cc-by-nc-nd3.0` ×14, `…nd4.0` ×3, `creativecommons.org/licenses/by/4.0` with or without trailing slash, `…/by-nc-nd/4.0/`, `https://ega-archive.org/dacs`, and `https://w3id.org/ejp-rd/resources/licenses/v1.0` (SIMPATHIC; a licence *collection*, not a licence).
- **Theme IRIs**: OBO PURLs (EATRIS, EGA), `identifiers.org` (EURO-NMD), Orphanet ORDO / BioPortal PURLs (EJPRD), `hpscreg.eu` cell-line IRIs (SIMPATHIC "Data Assets": 46 as `themeTaxonomy`).
- **Dates**: `fdpo:metadataIssued` `…SS.ffffffZ` (live FDPs) vs `…SSZ` (WikiPathways, ePROVIDE); EJPRD `dct:issued` on the 3 legacy entries has no `Z`.

### 5. Family notes
- **WikiPathways**: the thinnest Catalog (title, label, dates, `isPartOf`, `dcat:dataset`, `foaf:homePage`, a blank-node `conformsTo`). No publisher/licence/language/accessRights/identifier/description.
- **ePROVIDE**: adds `ldp:BasicContainer` + `ldp:contains` (its Dataset) because it is a static LDP-style document set.
- **EURO-NMD**: `dct:isPartOf` and `dct:conformsTo` still point at the *original* Freiburg FDP IRIs while the entry's own IRI is the Codeberg copy (identity mismatch inherent to static copies).
- **Test data**: `FDPP test catalog` has four `dcat:themeTaxonomy` IRIs under `http://example.org/`.

## Preliminary harmonization read
- *Non-destructive (add/alias):* accept both `dct:hasVersion` and `dcat:version`; accept both `dcat:theme`/`dcat:themeTaxonomy`; accept both keyword predicates; widen `dct:language`/`dct:license` to IRIs with normalisation rules.
- *Needs a decision:* is the thin WikiPathways/ePROVIDE shape a supported "lean" profile or a deviation? Should `contactPoint` be `vcard:Kind`-style (`Organization`/`Individual`) or an agent class?
- *Cleanup:* the 3 legacy Catalogs and the EATRIS literal-bnode bug.
