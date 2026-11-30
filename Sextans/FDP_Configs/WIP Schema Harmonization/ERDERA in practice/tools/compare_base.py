#!/usr/bin/env python3
"""Check the harvested ERDERA FDP metadata against the constraints in "../ERDERA Base/*.shacl".

Stdlib only.  Usage:  python3 compare_base.py [datadir]    (needs survey.py output in datadir)

!! This is NOT a SHACL engine.  The constraints below were transcribed BY HAND from the shape files
   (resource.shacl, catalog.shacl, dataset.shacl, distribution.shacl, data-service.shacl,
   patient-registry.shacl).  Only the constraint types those files use are supported:
   nodeKind, datatype, minCount, maxCount, sh:in, sh:hasValue, and sh:node (nested property constraints).
   Re-run a real validator (pyshacl) before relying on any number here.

Inheritance: every entry in the Index is typed dcat:Resource, so ResourceShape (targetClass dcat:Resource)
applies to all of them; class shapes apply on top.  Shapes are not sh:closed, so EXTRA predicates never fail.
sh:node on dct:publisher / dcat:contactPoint is applied to the value node whatever its rdf:type.

Writes datadir/base_conformance.csv : class, constraint, entries, failing, failure_kinds
"""
import csv, gzip, json, os, sys
from collections import Counter, defaultdict

D = "http://purl.org/dc/terms/"; DCAT = "http://www.w3.org/ns/dcat#"; FOAF = "http://xmlns.com/foaf/0.1/"
EJP = "https://w3id.org/ejp-rd/vocabulary#"; XSD = "http://www.w3.org/2001/XMLSchema#"
HDCAT = "http://data.europa.eu/healthdcat-ap#"; DPV = "https://w3id.org/dpv#"; ODRL = "http://www.w3.org/ns/odrl/2/"
VC = "http://www.w3.org/2006/vcard/ns#"; RDFS = "http://www.w3.org/2000/01/rdf-schema#"
RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"

# (name, path, nodeKind|None, datatype|None, min, max|None, in|None, hasValue|None, node-shape-name|None)
def C(name, path, kind=None, dt=None, mn=0, mx=None, in_=None, has=None, node=None):
    return dict(name=name, path=path, kind=kind, dt=dt, mn=mn, mx=mx, in_=in_, has=has, node=node)

ORG = [C("name", FOAF + "name", "L", None, 1, 1), C("description", D + "description", "L", None, 1, 1),
       C("logo", FOAF + "logo", "I", None, 0, 1), C("landingPage", DCAT + "landingPage", "I", None, 1, 1)]
AGENT = [C("url", VC + "url", "I", None, 1, 1)]
NODE = {"OrgShape": ORG, "AgentShape": AGENT}

RESOURCE = [  # resource.shacl :ResourceShape (targetClass dcat:Resource)
    C("title", D + "title", "L", None, 1, 1), C("description", D + "description", "L", None, 1, 1),
    C("landingPage", DCAT + "landingPage", "I", None, 0, 1),
    C("vpConnection", EJP + "vpConnection", "I", None, 0, 1, in_={EJP + "VPDiscoverable"}),
    C("theme", DCAT + "theme", "I", None, 1, None), C("keyword", DCAT + "keyword", "L", None, 1, None),
    C("logo", FOAF + "logo", "I", None, 0, 1), C("version", DCAT + "version", "L", None, 0, 1),
    C("identifier", D + "identifier", "L", None, 0, 1), C("language", D + "language", "I", None, 1, 1),
    C("license", D + "license", "I", None, 1, 1), C("accessRights", D + "accessRights", "I", None, 0, 1),
    C("publisher", D + "publisher", None, None, 1, 1, node="OrgShape"),
    C("contactPoint", DCAT + "contactPoint", None, None, 1, 1, node="AgentShape"),
    C("odrl:hasPolicy", ODRL + "hasPolicy", "I", None, 0, 1),
    C("issued", D + "issued", None, XSD + "dateTime", 0, 1), C("modified", D + "modified", None, XSD + "dateTime", 0, 1),
]
CLASS_SHAPES = {  # keyed by analysed class
    "Catalog": [C("foaf:homePage", FOAF + "homePage", "I", None, 0, 1)],
    "Dataset": [  # dataset.shacl (only the non-commented constraints)
        C("healthdcatap:healthCategory", HDCAT + "healthCategory", "I", None, 1, None, has="http://data.europa.eu/healthdcat-ap/vocabulary#RareDiseaseData"),
        C("dct:spatial", D + "spatial", "I", None, 1, None, has="http://data.europa.eu/nuts/code/EU"),
        C("dpv:hasPersonalData", DPV + "hasPersonalData", "I", None, 1, None, has=DPV + "HealthData"),
        C("healthdcatap:healthTheme", HDCAT + "healthTheme", "I", None, 1, None, has="http://www.wikidata.org/entity/Q55789681")],
    "Distribution": [  # distribution.shacl (note: file may not parse as Turtle; constraints read as intended)
        C("dcat:accessURL", DCAT + "accessURL", "I", None, 1, None), C("dct:format", D + "format", "I", None, 1, 1),
        C("dct:rights", D + "rights", "I", None, 1, 1),
        C("dcat:byteSize", DCAT + "byteSize", None, XSD + "nonNegativeInteger", 1, 1)],
    "DataService": [C("dcat:endpointURL", DCAT + "endpointURL", "I", None, 0, 1),
                    C("dcat:endpointDescription", DCAT + "endpointDescription", "I", None, 0, 1),
                    C("dct:type", D + "type", "I", None, 0, None),
                    C("dcat:servesDataset", DCAT + "servesDataset", "I", None, 0, 1)],
    "PatientRegistry": [C("ejp:populationCoverage", EJP + "populationCoverage", None, None, 0, None, node="Annotation")],
}
NODE["Annotation"] = [C("rdfs:label", RDFS + "label", "L", None, 0, None, in_={"National", "International", "Regional", "European"})]


def check(c, values):
    """values: list of SPARQL-JSON term dicts.  Returns list of failure kinds (empty = ok)."""
    f = []
    if len(values) < c["mn"]: f.append("missing" if not values else "too-few")
    if c["mx"] is not None and len(values) > c["mx"]: f.append("too-many")
    for v in values:
        t = v["type"]
        if c["kind"] == "L" and t != "literal": f.append("nodeKind"); break
        if c["kind"] == "I" and t != "uri": f.append("nodeKind"); break
    for v in values:
        if c["dt"] and (v["type"] != "literal" or v.get("datatype") != c["dt"]): f.append("datatype"); break
    if c["in_"] is not None and any(v["value"] not in c["in_"] for v in values): f.append("not-in-enum")
    if c["has"] and values and not any(v["value"] == c["has"] for v in values): f.append("wrong-value")
    return f


def validate(triples, subject, constraints):
    """-> {constraint_name: [failure kinds]} (only failing constraints)"""
    out = {}
    by_s = defaultdict(list)
    for t in triples: by_s[t["s"]["value"]].append(t)
    for c in constraints:
        vals = [t["o"] for t in by_s[subject] if t["p"]["value"] == c["path"]]
        kinds = check(c, vals)
        if c["node"] and vals:   # nested property constraints on each value node
            for v in vals:
                for sc in NODE[c["node"]]:
                    sub = [t["o"] for t in by_s.get(v["value"], []) if t["p"]["value"] == sc["path"]]
                    kinds += ["node:%s:%s" % (sc["name"], k) for k in check(sc, sub)]
        if kinds: out[c["name"]] = kinds
    return out


def analysed_class(entry, triples):
    types = {t["o"]["value"] for t in triples if t["s"]["value"] == entry["uri"] and t["p"]["value"] == RDF_TYPE}
    if types & {"https://w3id.org/fdp/fdp-o#FAIRDataPoint", "https://w3id.org/fdp/fdp-o#FairDataPoint"}: return "FAIRDataPoint"
    if EJP + "PatientRegistry" in types: return "PatientRegistry"
    return entry["type"]


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
    snap = json.load(gzip.open(os.path.join(d, "index-snapshot.json.gz"), "rt"))
    N = Counter(); fails = defaultdict(lambda: defaultdict(Counter)); clean = Counter(); order = {}
    for u, v in snap.items():
        cls = analysed_class(v["entry"], v["triples"]); N[cls] += 1
        res = validate(v["triples"], u, RESOURCE + CLASS_SHAPES.get(cls, []))
        # a Dataset/Catalog/... is also a Resource; extra class shapes only where declared above
        for c in RESOURCE + CLASS_SHAPES.get(cls, []):
            order.setdefault((cls, c["name"]), len(order))
            if c["name"] in res:
                fails[cls][c["name"]]["__n"] += 1
                for k in set(res[c["name"]]): fails[cls][c["name"]][k] += 1
        if not res: clean[cls] += 1
    with open(os.path.join(d, "base_conformance.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["class", "constraint", "entries", "failing", "failure_kinds"])
        for (cls, name), _ in sorted(order.items(), key=lambda x: (x[0][0], x[1])):
            fc = fails[cls][name]
            w.writerow([cls, name, N[cls], fc["__n"], "; ".join("%s:%d" % (k, n) for k, n in sorted(fc.items()) if k != "__n")])
        for cls in sorted(N): w.writerow([cls, "(entries with NO failing constraint)", N[cls], N[cls] - clean[cls], ""])
    print({c: "%d/%d fully conformant" % (clean[c], N[c]) for c in sorted(N)})


if __name__ == "__main__":
    main()
