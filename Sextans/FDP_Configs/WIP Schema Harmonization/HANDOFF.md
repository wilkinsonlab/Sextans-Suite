# HANDOFF: Schema Harmonization, session of 2026-11-30 (morning)

Paused abruptly (user switched to an emergency project). Nothing is committed; the whole `WIP Schema Harmonization/` folder is untracked and safe to commit (user said so).

## Where everything is
`ERDERA in practice/` (all new this session; start at its `README.md`):

| File | What |
|---|---|
| `README.md` | method, 116/122 "healthy" definition, source families, cross-cutting differences, caveats |
| `Catalog.md`, `Dataset.md`, `Distribution.md`, `DataService.md`, `FAIRDataPoint.md`, `PatientRegistry.md`, `HelperNodes.md` | per-class observations, split as requested |
| `Comparison-with-ERDERA-Base.md` | practice vs `../ERDERA Base/*.shacl` (the follow-up request) |
| `data/predicate_matrix.csv`, `entries_healthy.csv`, `base_conformance.csv`, `index-snapshot.json.gz` | machine-readable results + full triple snapshot (re-analyse offline) |
| `tools/survey.py`, `tools/compare_base.py` | regenerate everything (`python3 -I tools/survey.py data`, then `python3 -I tools/compare_base.py data`; stdlib only) |

`ERDERA Base/`, `HealthRI/`, `LeanFDP/` were not touched (HealthRI and LeanFDP are still empty).

## What was done
1. Surveyed the ERDERA Lean FDP Index (https://erdera-vp-index.linkeddata.systems/), 122 entries; "healthy" = `accepted`, 0 failures, no warnings -> **116** (6 DataServices excluded: dead endpoint hosts). Data pulled per named graph via its public SPARQL endpoint (`POST /sparql`; one query per entry because Virtuoso caps sorted results at 10k rows; Cloudflare 403s the default Python-urllib User-Agent, so send a custom one).
2. Profiled predicates per class (Catalog 23, Dataset 33, Distribution 36, DataService 15, FAIRDataPoint 8, PatientRegistry 1). FDP roots and the PatientRegistry are split out of the Index's own `type` field (it files 6 of 8 FDP roots under `DataService`).
3. Compared against ERDERA Base. Every entry is a `dcat:Resource` (116/116), so `ResourceShape` applies to all classes, as the user described.

## Key findings (full detail in the files)
- Core is highly consistent; profile UUIDs are identical across hosts. EJPRD-wp13 is 72% of the sample, so "norm" = what it does.
- Competing predicates: `dct:hasVersion` 93 vs `dcat:version` 12; `dcat:keyword` 30 vs `dct:keyword` 22 (the 6 using both have identical values); `dcat:theme` vs `dcat:themeTaxonomy` (Catalogs); legacy `purl.org/ejp-rd` and `rdf.biosemantics.org/ontologies/fdp-o#` namespaces published *alongside* modern ones.
- Shape variance: publisher/contact nodes (bnode / named / ORCID IRI / EATRIS literal `"_:…"` = upstream bnode serialization bug); `fdp-o:FairDataPoint` (WikiPathways) vs `FAIRDataPoint`; lower-case `dcat:dataService` used as a class on 13 nodes; `dcat:accessService` on DataServices (DCAT puts it on Distributions); `file:///home/runner/...` publisher IRI on 2 Datasets; `FDPP test` resources with `example.org` values are live in the Index.
- Static/"document-based" FDPs (WikiPathways, ePROVIDE, partly EURO-NMD) are far thinner than live-FDP output.
- ERKReg is modelled three ways in one FDP (Catalog, Dataset, `ejp:PatientRegistry`); the PatientRegistry is the only entry without `ejprd:vpConnection`.
- **ERDERA Base comparison:** only **2/116** entries pass (both EGA's: Catalog + FDP root). Biggest gaps: publisher-as-Organization with description+landingPage (114 fail), contactPoint (85), `dcat:keyword` (86), `dcat:theme` (70). The 4 EHDS/DPV Dataset statements and `dct:format`/`dct:rights` on Distributions are published by nobody. Base is *narrower* than practice on `vpConnection` (allows only `VPDiscoverable`, max 1; 15 entries also have `VPContentDiscovery`).

## Caveats / unverified (please read before relying on any number)
- **No SHACL engine was run.** `rdflib`/`pyshacl` were not installed and there is no pip (venv creation failed). `compare_base.py` uses constraints I **transcribed by hand** (nodeKind, datatype, min/maxCount, sh:in, sh:hasValue, sh:node). Treat counts as "very likely". `sh:node` on publisher/contact was applied to the value node regardless of its `rdf:type`; a `targetClass`-only reading would remove most of the 114 publisher failures (see Comparison §7.8).
- **`ERDERA Base/distribution.shacl` probably does not parse** (`] , sh:property [` x3). Not confirmed with a parser. If it really fails, Distributions are ungoverned.
- Raw-vs-Index check was only possible for EATRIS and EURO-NMD. The Leiden host behind `w3id.org/ejp-rd/fairdatapoints/wp13` has a self-signed certificate; I did **not** bypass verification (an attempt with `-k` was denied by the permission classifier and I did not retry). EJPRD-wp13 conclusions therefore rest on the Index's copy. The Index adds `rdfs:isDefinedBy` to every graph (ignored in all counts).
- From recollection, flagged in text: the FOAF term is `homepage` (lower case), whereas Base and 8 Catalogs use `foaf:homePage`.
- Ad-hoc exploration scripts lived in the session scratchpad (`/tmp/claude-1000/...`) and may be gone; everything needed to reproduce is in `tools/` and `data/`.
- Wrong-then-corrected during the session (already fixed in the files; mentioned so you can trust the current text): README date-format cross-reference, several Catalog/Dataset/Distribution/DataService counts, FDP version/publisher cells, helper-node counts.

## Open questions for Mark (not yet answered)
1. Is the thin shape of the static FDPs (WikiPathways/ePROVIDE) a supported "lean" profile or a deviation?
2. Is it intended that `Resource` inheritance makes `theme`, `keyword`, `contactPoint` and an Organisation-style publisher mandatory for Distributions, DataServices and FDP roots? It is the main reason those classes cannot pass.
3. `sh:hasValue` in `dataset.shacl` (EU / RareDiseaseData / Q55789681): meant as "at least one of / or more specific" (`sh:in`)?
4. Should `ejp:PatientRegistry` also be typed `dcat:Dataset` (so Dataset-targeting tools see it)?

## Suggested next steps (in order)
1. Parse `ERDERA Base/*.shacl` with a real parser; fix/confirm `distribution.shacl`.
2. Run `pyshacl` (install in a venv/another machine) with the Base shapes over `data/index-snapshot.json.gz` (convert the SPARQL-JSON bindings to RDF; bnodes are `nodeID://…`) to replace the hand-encoded numbers.
3. Raw-fetch EJPRD-wp13 resources if the cert situation is resolved, to confirm Index-vs-raw for the dominant family.
4. Start the other folders the README anticipates: `HealthRI/` and `LeanFDP/` (same method: per-class predicate matrix, then diff against Base and against `ERDERA in practice`). Use the "easy vs destructive" framing from the top-level README (the per-class files end with a "Preliminary harmonization read").
5. Consider a harmonised target: Base choices that practice should follow (`dcat:keyword`, `dcat:theme`, literal `dct:identifier`, `xsd:dateTime`), Base changes to match practice (`vpConnection` enum, restore `conformsTo`, `mediaType` vs `dct:format`, optional `byteSize`), and naming the FDP-software layer (`fdpo:metadata*`, `hasPart/isPartOf`, `rdfs:label`, metrics links) explicitly.

## To resume
Open `ERDERA in practice/README.md`, then `Comparison-with-ERDERA-Base.md` §7-8. Say "continue the schema harmonization from HANDOFF.md".
