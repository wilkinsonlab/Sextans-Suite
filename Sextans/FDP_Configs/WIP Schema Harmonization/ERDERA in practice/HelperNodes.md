# Helper nodes (not registered entries, but in every graph)

These are the nodes hanging off the primary resources. Counts for the Agent and Contact tables are **references from the 116 primary resources** to a value node (a node shared within one graph counts once per reference); the other sections count nodes. All from the Index snapshot.

## Agent nodes: `dct:publisher` and `dct:creator`

| Node shape | n | Families |
|---|---:|---|
| `foaf:Agent` + `foaf:name` | 56 (blank) + 15 (IRI-named) | EJPRD ×70, ciroco |
| `foaf:Agent` + `foaf:name` + `foaf:logo` | 16 (blank) + 1 (IRI) | EJPRD ×12, EATRIS ×5 |
| `foaf:Organization` + `foaf:name` (one also `foaf:logo`) | 6 | SIMPATHIC |
| `foaf:Agent` + `foaf:Organization` + `foaf:name` (the SIMPATHIC IRI node also `foaf:logo`) | 5 (blank) + 1 (IRI) | EURO-NMD ×5, SIMPATHIC |
| `foaf:Organization` + `foaf:name` + `foaf:homepage` + `foaf:logo` | 4 | ePROVIDE |
| `foaf:Organization` + name + `dcat:landingPage` + `dct:description` + logo | 2 (1 blank, 1 IRI) | EGA |
| `foaf:Agent` + `dct:title` + name + `foaf:page` | 1 | WikiPathways |
| `foaf:Agent`+`foaf:Organisation` (UK spelling) with title/description/identifier/location/page | 2 | EJPRD (FDPP test) |
| **literal string** `"_:3459d4ed…"` | 1 | EATRIS Catalog |
| `dct:creator` → IRI node `https://www.ejprarediseases.org/` (`foaf:Agent`, name) | 16 | EJPRD |

- Blank-node vs IRI-named: EJPRD-wp13 mixes both.
- ORCID IRIs are used as publisher on 5 Datasets + 6 Distributions (EJPRD); 2 Datasets have a `file:///home/runner/work/…` IRI (see [Dataset.md](Dataset.md)).
- Only **EGA** gives an organisation `dct:description` and `dcat:landingPage` (needed by ERDERA Base: see the comparison).
- The 2 spelled `foaf:Organisation` are the FDPP test data and no real vocabulary term.

## Contact nodes: `dcat:contactPoint`

| Node shape | n | Families |
|---|---:|---|
| `vcard:Agent` + `vcard:url` (blank) | 24 | EJPRD, SIMPATHIC, EGA, EATRIS |
| `vcard:Agent` + `vcard:url` (IRI-named, usually the project home page) | 4 (+1 with `vcard:fn`) | EATRIS, SIMPATHIC |
| `vcard:Organization` + `vcard:fn` (blank) | 8 | EURO-NMD, ePROVIDE |
| `vcard:Organization` + `vcard:fn` + `vcard:url` + `vcard:hasURL` (blank) | 1 | ePROVIDE |
| untyped IRI node + `vcard:url` | 1 | WikiPathways |
| literal string | 1 | EATRIS |

`vcard:Agent` is the class used by the 4 live-FDP families (ERDERA Base's `:AgentShape` targets it too). `vcard:Organization`+`vcard:fn` appears only where the FDP was hand-authored (EURO-NMD, ePROVIDE) and carries a *name*, not a URL.

## Identifier and rights nodes (FDP reference-implementation pattern)

| Node | n | Shape |
|---|---:|---|
| `datacite:Identifier` (`…#identifier`) | 109 | `dct:identifier "<the resource's own IRI>"` (literal). Normally one per resource, linked by `fdpo:metadataIdentifier`; EURO-NMD defines some it never links (e.g. the Catalog's). |
| `dct:RightsStatement` (`…#accessRights`) | 101 | `dct:description` literal only: "This resource has no access restriction" / "Contact the owner/curator of this resource…" |

## FAIR-metrics nodes (`sio:SIO_000628` → untyped nodes)
198 nodes on EJPRD ×168, SIMPATHIC ×14, EATRIS ×12, EGA ×4. Each has one `sio:SIO_000628` IRI and one `sio:SIO_000332` IRI (the FAIR-metric/spec it refers to, e.g. RFC 3986, Wikidata Q8777) and no `rdf:type`; each primary resource links two of them. Present only on live FDPs.

## Profile-label nodes
103 untyped nodes `…/profile/<uuid>` with an `rdfs:label` ("Dataset Profile", …): the only evidence in the Index for *which* profile a resource claims; the profile *content* is not harvested.

## LDP containers (`ldp:DirectContainer`)
134 nodes (EJPRD ×98, SIMPATHIC ×16, EATRIS ×6, EGA ×6, ePROVIDE ×3, EURO-NMD ×3, ciroco, WikiPathways), each with `dct:title` ("Distributions", "Datasets", …), `ldp:hasMemberRelation` (e.g. `dcat:distribution`, `dcat:accessService`), `ldp:membershipResource`, `ldp:contains`, and `dct:hasPart` pointing to its members. This is FDP housekeeping that the `dct:hasPart` triple on each resource also refers to; it never appears in ERDERA Base. ePROVIDE additionally types its *entries* `ldp:BasicContainer`.

## Other
- **`dcat:dataService`** (lower-case `d`) as a node *type*: 13 EJPRD DataService helper nodes (see [DataService.md](DataService.md)).
- **`sio:SIO_001166`** population-coverage annotation (PatientRegistry).
- **WikiPathways** bundles sibling resources (Catalog, Dataset, 4 Distributions) as nodes inside the FDP root's graph; they are *also* registered separately.
