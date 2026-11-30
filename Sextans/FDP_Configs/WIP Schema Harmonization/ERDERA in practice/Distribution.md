# Distribution: 36 healthy entries

EJPRD-wp13 28 · WikiPathways 4 · EURO-NMD 2 · SIMPATHIC 1 · ePROVIDE 1.
Type set: `dcat:Distribution` + `dcat:Resource`.
Full counts: [data/predicate_matrix.csv](data/predicate_matrix.csv) (filter `class = Distribution`).

## Core

| Predicate | n/36 | Who is missing |
|---|---:|---|
| `dct:title`, `ejprd:vpConnection` | 36 | – |
| `dcat:mediaType` | 33 | WikiPathways ×2 (GMT, GPML), ePROVIDE |
| `dct:language`, `dct:license`, `dct:publisher`, `fdpo:metadataIssued/Modified` | 32 | WikiPathways ×4 |
| `rdfs:label`, `fdpo:metadataIdentifier` | 31 | WikiPathways ×4, ePROVIDE (label) / EURO-NMD "REDCap" (identifier) |
| `dct:accessRights`, `dct:hasPart`, `dct:isPartOf` | 31 | WikiPathways ×4, ePROVIDE |
| `dct:conformsTo`, `dct:hasVersion` | 30 | WikiPathways ×4, ePROVIDE, + 1 EURO-NMD (conformsTo) / SIMPATHIC (hasVersion) |
| `sio:SIO_000628` (FAIR-metrics link) | 29 | WikiPathways ×4, ePROVIDE, EURO-NMD ×2 |
| `dcat:accessURL` | 24 | |
| `dct:description` | 19 | |
| `dcat:downloadURL` | 16 | |

## Differences

### 1. How the data is reached: the class's real variability
Only 4 of 36 have *no* URL at all; the other 32 split as follows.

| `accessURL` | `downloadURL` | n | Who |
|:-:|:-:|---:|---|
| ✓ | ✓ | 8 | EJPRD ×8 (1 also has `accessService` + `dcat:format`, 5 have `byteSize`) |
| ✓ | – | 16 | EJPRD ×14, EURO-NMD, ePROVIDE |
| – | ✓ | 8 | EJPRD ×5, SIMPATHIC, WikiPathways ×2 |
| – | – | 4 | EJPRD ×1, EURO-NMD ×1 (RDF dump), WikiPathways ×2 (GMT, GPML) |

- **`dcat:accessService`** (6, all EJPRD): links a Distribution to a registered DataService (the REST-API distributions).
- **Same IRI used for both `accessURL` and `downloadURL`** on 2 Distributions.
- **7 URLs are plain `http://`**; 4 accessURLs sit on 2 hosts the Index itself reports as unresolvable in the excluded DataService warnings (`ejprd.fair-dtls.surf-hosted.nl:8061` ×3, `ejp-rd-dev1.vm.cesnet.cz` ×1). Healthy-by-the-Index means *the metadata was retrievable*, not that the data is reachable.
- **`dcat:byteSize`** (5, EJPRD) is a plain literal with no `xsd:` datatype.

### 2. `dcat:mediaType` is never an IANA IRI and not always a media type
33 values, all plain literals, 13 distinct. Conformant: `application/json` ×6, `text/html` ×5, `text/csv` ×5, `application/gzip` ×4, `application/zip` ×3, `text/turtle` ×2, `application/vnd.ms-excel`, `application/sparql-results+json`, `text/plain`. **Non-conformant (5):** `xlsx` ×2, `RDF`, `relational data`, `plain/text`. `dcat:format` (1: `"Metabolights Study Model"`) is used for the thing `mediaType` was being stretched to cover.

### 3. Competing predicates
| Concept | Variants | Detail |
|---|---|---|
| Version | `dct:hasVersion` **30** (EJPRD ×28, EURO-NMD ×2) · `dcat:version` **1** (EJPRD, *and* it also has `hasVersion`) · none **6** (WikiPathways ×4, ePROVIDE, SIMPATHIC) | |
| VP flag namespace | legacy `purl.org/ejp-rd/vocabulary/vpConnection` **3** (EJPRD; all duplicate the modern one) | cf. [Dataset](Dataset.md) |
| `personalData` | legacy namespace ×2 (EJPRD: "Core Registry data dictionary", "e-REC Data Dictionary") · modern ×1 (SIMPATHIC) | |
| Dates | `dct:issued/modified` on only **2** (ePROVIDE, EJPRD) | ePROVIDE's is `xsd:date` (`2025-11-04`), EJPRD's `xsd:dateTime`; elsewhere the profile relies on `fdpo:` dates only |

### 4. Object shapes
- **`dct:publisher`**: blank-node `foaf:Agent`/`Organization` ×26 · **ORCID IRI ×6** (all EJPRD; a person as publisher).
- **`dcat:contactPoint`** (6 only): always a blank node (`vcard:Agent`/`vcard:Organization`), never IRI-named.
- **`dct:language`**: `http://…/iso639-1/en` ×29 · `https://…/en` ×2 · `https://…/iso639-2/eng` ×1 (SIMPATHIC).
- **`dct:license`**: rdflicense `cc-by-nc-nd3.0` ×19 · CC BY-NC 4.0 (no trailing slash) ×4 · CC BY 4.0 with `/` ×4 and without ×3 · `expasy.org/terms-of-use` ×1 (a *page*, not a licence) · `http://example.org/license` ×1 (FDPP test).
- **`dct:conformsTo`**: default Distribution Profile `…/profile/02c649de-…` ×30 (EJPRD, EURO-NMD, SIMPATHIC).

### 5. Family notes
- **WikiPathways (4)** is where the difference is. The two RDF distributions (`index.ttl#gpml`, `#wp`) have only title, VP flag, `downloadURL`, `mediaType`. The GMT and GPML distributions carry **only a title and the VP flag**: no URL, no media type. They are valid DCAT but not useful for access.
- **ePROVIDE (1)**: `accessURL` + description/licence/language/publisher/dates/keywords/theme/logo/landing page/contact. No label, `conformsTo`, `accessRights`, `isPartOf`, `hasVersion`, or metrics node.
- **EURO-NMD (2)**: both follow the default shape apart from the metrics link (the REDCap one also lacks `conformsTo` and `metadataIdentifier`); the RDF one has *no* URL (the Distribution's own IRI is the download), the REDCap one has an `accessURL`. Both `dct:isPartOf` the Codeberg `dataset.ttl` while their `accessRights` etc. still point at Freiburg IRIs, a mixed identity.
- **SIMPATHIC (1)**: `downloadURL` only; `language` from ISO 639-2; `ejprd:personalData`, `dct:keyword`, `dcat:theme` (MONDO), `foaf:logo`.
- **EJPRD (28)** includes repeated titles (`EJPRD REST API` ×4, `HTML distribution` ×3), "Access distribution of : …" / "Downloadable distribution of : …" templated titles, and the `FDPP Test Distribution` (`example.org` licence/accessRights/logo/page).

## Preliminary harmonization read
- *Non-destructive:* tolerate any combination of `accessURL`/`downloadURL`; add a note that `dcat:accessService` exists; `dct:hasVersion ⇔ dcat:version`; drop the legacy `purl.org` triples.
- *Needs a rule:* "a Distribution must carry at least one of `accessURL`/`downloadURL`" would currently fail 4 healthy entries (2 WikiPathways, 1 EURO-NMD, 1 EJPRD). Whether `mediaType` should be constrained to IANA values (it would fail 5).
- *Cleanup:* WikiPathways GMT/GPML URLs; `byteSize` datatype.
