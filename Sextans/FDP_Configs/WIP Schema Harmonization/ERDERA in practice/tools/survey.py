#!/usr/bin/env python3
"""Survey the ERDERA Lean FDP Index: which predicates do healthy entries actually use, per class?

Stdlib only.  Usage:  python3 survey.py [outdir]

Writes into outdir (default: ../data):
  index-snapshot.json.gz   - every healthy entry + all triples in its named graph (reproducibility)
  predicate_matrix.csv     - class x predicate: how many entries use it, split by source "family"
  entries_healthy.csv      - the entries analysed (uri, title, index type, analysed class, family)

"Healthy" = status 'accepted' (not 'accepted_with_warning'), 0 consecutive failures, no warnings.
Analysed class: FAIRDataPoint (typed fdp-o:FAIRDataPoint / FairDataPoint) and PatientRegistry
(typed ejprd:PatientRegistry) are split out of the Index's own 'DataService' / generic typing.
rdfs:isDefinedBy is ignored: the Index adds it to every graph (absent from e.g. raw EATRIS output).

Note: the Index sits behind Cloudflare, which 403s the default Python-urllib User-Agent.
"""
import csv, gzip, json, os, sys, urllib.parse, urllib.request
from collections import Counter, defaultdict

BASE = "https://erdera-vp-index.linkeddata.systems"
UA = "fdp-schema-survey/0.1"
RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
IGNORE = {"http://www.w3.org/2000/01/rdf-schema#isDefinedBy"}

PREFIXES = [
    ("http://purl.org/dc/terms/", "dct:"), ("http://www.w3.org/ns/dcat#", "dcat:"),
    ("http://xmlns.com/foaf/0.1/", "foaf:"), ("https://w3id.org/fdp/fdp-o#", "fdpo:"),
    ("http://rdf.biosemantics.org/ontologies/fdp-o#", "LEGACY-fdpo:"),
    ("http://www.w3.org/2006/vcard/ns#", "vcard:"), ("http://www.w3.org/1999/02/22-rdf-syntax-ns#", "rdf:"),
    ("http://www.w3.org/2000/01/rdf-schema#", "rdfs:"), ("http://www.w3.org/ns/ldp#", "ldp:"),
    ("http://purl.org/spar/datacite/", "datacite:"), ("https://w3id.org/ejp-rd/vocabulary#", "ejprd:"),
    ("http://purl.org/ejp-rd/vocabulary/", "LEGACY-ejprd:"), ("http://semanticscience.org/resource/", "sio:"),
]
FAMILIES = [
    ("w3id.org/ejp-rd/fairdatapoints/wp13", "EJPRD-wp13"), ("w3id.org/simpathic", "SIMPATHIC"),
    ("fdp.wikipathways", "WikiPathways"), ("euro-nmd", "EURO-NMD"), ("fdp.eatris", "EATRIS"),
    ("ega-archive", "EGA"), ("erdera.github.io", "ePROVIDE"), ("ciroco", "ciroco"),
]


def short(iri):
    for a, b in PREFIXES:
        if iri.startswith(a):
            return b + iri[len(a):]
    return iri


def family(uri):
    return next((n for k, n in FAMILIES if k in uri), "other")


def http(path, data=None, accept="application/json"):
    req = urllib.request.Request(BASE + path, data=data, headers={"Accept": accept, "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def sparql(q):
    return http("/sparql", urllib.parse.urlencode({"query": q}).encode(), "application/sparql-results+json")["results"]["bindings"]


def analysed_class(entry, triples):
    types = {short(t["o"]["value"]) for t in triples if t["s"]["value"] == entry["uri"] and t["p"]["value"] == RDF_TYPE}
    if types & {"fdpo:FAIRDataPoint", "fdpo:FairDataPoint"}:
        return "FAIRDataPoint"
    if "ejprd:PatientRegistry" in types:
        return "PatientRegistry"
    return entry["type"]


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
    os.makedirs(out, exist_ok=True)
    entries = http("/entries?limit=1000&offset=0&sort=title&order=asc")["entries"]
    healthy = [e for e in entries if e["status"] == "accepted" and not e["warnings"] and e["consecutive_failures"] == 0]
    print(f"{len(entries)} entries, {len(healthy)} healthy")

    snap = {}
    for e in healthy:
        rows = sparql("SELECT ?s ?p ?o WHERE { GRAPH <%s> { ?s ?p ?o } }" % e["uri"])
        snap[e["uri"]] = {"entry": e, "triples": rows}
    with gzip.open(os.path.join(out, "index-snapshot.json.gz"), "wt") as f:
        json.dump(snap, f)

    N = Counter()
    fam_n = defaultdict(Counter)
    use = defaultdict(lambda: defaultdict(lambda: {"fam": Counter(), "kinds": Counter()}))
    with open(os.path.join(out, "entries_healthy.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["uri", "title", "index_type", "analysed_class", "family"])
        for u, v in snap.items():
            cls = analysed_class(v["entry"], v["triples"]); fam = family(u)
            N[cls] += 1; fam_n[cls][fam] += 1
            w.writerow([u, " ".join(v["entry"]["title"].split()), v["entry"]["type"], cls, fam])
            seen = set()
            for t in v["triples"]:
                if t["s"]["value"] != u or t["p"]["value"] in IGNORE:
                    continue
                p = short(t["p"]["value"]); o = t["o"]
                kind = {"uri": "IRI", "bnode": "bnode"}.get(o["type"]) or "literal"
                use[cls][p]["kinds"][kind] += 1
                if p not in seen:
                    use[cls][p]["fam"][fam] += 1; seen.add(p)
    with open(os.path.join(out, "predicate_matrix.csv"), "w", newline="") as f:
        fams = [n for _, n in FAMILIES]
        w = csv.writer(f)
        w.writerow(["class", "predicate", "entries_using", "entries_in_class", "object_kinds"] + fams)
        for cls in sorted(use):
            w.writerow([cls, "(class size by family)", N[cls], N[cls], ""] + [fam_n[cls].get(x, 0) for x in fams])
            for p, r in sorted(use[cls].items(), key=lambda x: (-sum(x[1]["fam"].values()), x[0])):
                w.writerow([cls, p, sum(r["fam"].values()), N[cls],
                            "; ".join(f"{k}:{n}" for k, n in r["kinds"].most_common())] + [r["fam"].get(x, 0) for x in fams])
    print(dict(N))


if __name__ == "__main__":
    main()
