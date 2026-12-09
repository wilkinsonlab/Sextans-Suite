#!/usr/bin/env python3
"""Compute every (entry, issue) instance for the strategy workbook.  Stdlib only; used by build_workbook.py.

Three sources of issues:
  * HealthRI  : shacl_lite validation against ../HealthRI/FairDataPointShape (Catalog, Dataset, Distribution, DataService)
  * ERDERA Base: shacl_lite against ../ERDERA Base (all but distribution.shacl, which does not parse; the four
                 Distribution constraints come from the hand-encoded compare_base.py)
  * Practice  : detectors for hygiene problems found in the survey (legacy namespaces, typos, leaks, ...)
FDP roots and the PatientRegistry have no HealthRI schema; they get "not governed" issues instead of HealthRI failures
(the 6 roots that also carry dcat:DataService would otherwise be validated as services: see issue P-ROOT-DS).
"""
import gzip, json, os, re, sys
from collections import defaultdict, OrderedDict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shacl_lite as S
import compare_shapes as CS
import compare_base as CB

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
DCAT = "http://www.w3.org/ns/dcat#"; DCT = "http://purl.org/dc/terms/"; FDPO = "https://w3id.org/fdp/fdp-o#"
EJP = "https://w3id.org/ejp-rd/vocabulary#"
HRI_CLASSES = {"Catalog", "Dataset", "Distribution", "DataService"}


def group_of(kinds):
    """Failure kinds from shacl_lite -> {group: detail}"""
    g = defaultdict(list)
    for k in kinds:
        if k.startswith("node:"):
            g["incomplete nested node"].append(k[5:])
        elif k in ("missing", "too-few"):
            g["missing"].append(k)
        elif k == "too-many":
            g["too many values"].append(k)
        else:
            g["invalid value"].append(k)
    return {k: "; ".join(sorted(set(v))) for k, v in g.items()}


def short_req(label):
    return label


def load_entries():
    snap = json.load(gzip.open(os.path.join(DATA, "index-snapshot.json.gz"), "rt"))
    entries = []
    for i, (u, v) in enumerate(sorted(snap.items(), key=lambda kv: (kv[1]["entry"]["type"], kv[1]["entry"]["title"], kv[0])), 1):
        by_s = S.index_by_subject(v["triples"])
        cls, types = CS.analysed_class(v["entry"], by_s)
        host = u.split("/")[2]
        entries.append(dict(id="E%03d" % i, uri=u, title=" ".join(v["entry"]["title"].split()), index_type=v["entry"]["type"],
                            cls=cls, family=CS.survey_family(u), host=host, triples=v["triples"], by_s=by_s, types=types))
    return entries


def run_shapes(entries):
    """-> list of dict(entry_id, target, cls, req, group, detail)"""
    out = []
    hri = CS.load("healthri"); base = CS.load("base")
    for e in entries:
        u, by_s, types = e["uri"], e["by_s"], e["types"]
        # --- HealthRI (only the four real-resource classes)
        if e["cls"] in HRI_CLASSES:
            for name, shapes in hri:
                for iri, sh in shapes.items():
                    if set(sh["targets"]) & types and sh["props"]:
                        for ps in sh["props"]:
                            vals = [o for p, o in by_s.get(u, []) if p == ps.path]
                            f = S.check_prop(ps, vals, shapes, by_s)
                            if not vals: f = [k for k in f if k in ("missing", "too-few")]
                            for grp, det in group_of(f).items():
                                out.append(dict(eid=e["id"], target="HealthRI", cls=e["cls"], req=S._short(ps.path), group=grp, detail=det, ps=ps, nvals=len(vals)))
        # --- ERDERA Base
        for name, shapes in base:
            for iri, sh in shapes.items():
                if set(sh["targets"]) & types and sh["props"]:
                    for ps in sh["props"]:
                        vals = [o for p, o in by_s.get(u, []) if p == ps.path]
                        f = S.check_prop(ps, vals, shapes, by_s)
                        if not vals: f = [k for k in f if k in ("missing", "too-few")]
                        for grp, det in group_of(f).items():
                            out.append(dict(eid=e["id"], target="ERDERA Base", cls=e["cls"], req=S._short(ps.path), group=grp, detail=det, ps=ps, nvals=len(vals)))
        if e["cls"] == "Distribution":   # distribution.shacl does not parse: hand-encoded constraints
            res = CB.validate(e["triples"], u, CB.CLASS_SHAPES["Distribution"])
            cmap = {c["name"]: c for c in CB.CLASS_SHAPES["Distribution"]}
            for name, kinds in res.items():
                for grp, det in group_of(kinds).items():
                    out.append(dict(eid=e["id"], target="ERDERA Base", cls=e["cls"], req=name, group=grp, detail=det, ps=cmap[name], nvals=-1))
    return out


def has_pred(e, p): return any(pp == p for pp, _ in e["by_s"].get(e["uri"], []))
def vals_of(e, p): return [o for pp, o in e["by_s"].get(e["uri"], []) if pp == p]


def detectors(entries):
    """-> list of dict(entry_id, issue_key, detail).  Issue keys are stable strings used by build_workbook."""
    out = []
    def add(e, key, detail=""): out.append(dict(eid=e["id"], key=key, detail=detail))
    for e in entries:
        u = e["uri"]; types = e["types"]; by_s = e["by_s"]; trip = e["triples"]
        is_root = bool(types & {FDPO + "FAIRDataPoint", FDPO + "FairDataPoint"})
        if is_root and DCAT + "DataService" in types: add(e, "P-ROOT-DS", "FDP root also typed dcat:DataService")
        if FDPO + "FairDataPoint" in types: add(e, "P-TYPO-FDP", "rdf:type fdp-o:FairDataPoint")
        legacy_vp = [p for p, _ in by_s.get(u, []) if p.startswith("http://purl.org/ejp-rd/vocabulary/")]
        if legacy_vp: add(e, "P-LEG-VP", ", ".join(sorted({p.rsplit("/", 1)[-1] for p in legacy_vp})))
        if any(p.startswith("http://rdf.biosemantics.org/ontologies/fdp-o#") for p, _ in by_s.get(u, [])): add(e, "P-LEG-FDPO", "legacy fdp-o issued/modified")
        if e["cls"] == "DataService" and has_pred(e, DCAT + "accessService"): add(e, "P-ACCSVC-DS", "dcat:accessService on the DataService itself")
        if any(o["value"] == DCAT + "dataService" for t in trip if t["p"]["value"] == S.RDF_TYPE for o in [t["o"]]): add(e, "P-LOWER-DS", "helper node typed dcat:dataService")
        for p in (DCT + "publisher", DCAT + "contactPoint"):
            for o in vals_of(e, p):
                if o["type"] == "literal": add(e, "P-LITBNODE", "%s is the literal %r" % (S._short(p), o["value"][:24]))
        if any(t["o"]["type"] == "uri" and t["o"]["value"].startswith("file:") for t in trip): add(e, "P-FILEIRI", "file:/// IRI in the graph")
        if any(t["o"]["type"] == "uri" and "//example.org" in t["o"]["value"] for t in trip if t["s"]["value"] == u): add(e, "P-TEST", "example.org values")
        if any(t["o"]["type"] == "literal" and ("Ã©" in t["o"]["value"] or "Ã¨" in t["o"]["value"]) for t in trip): add(e, "P-MOJIBAKE", "double-encoded UTF-8 literal")
        if has_pred(e, DCT + "hasVersion"):
            if e["cls"] == "Dataset" and not has_pred(e, DCAT + "version"): add(e, "P-VER-DS", "dct:hasVersion only")
            elif e["cls"] != "Dataset": add(e, "P-VER-OTHER", "dct:hasVersion on " + e["cls"])
        if has_pred(e, DCT + "keyword"): add(e, "P-DCTKW", "also has dcat:keyword" if has_pred(e, DCAT + "keyword") else "dct:keyword only")
        if e["cls"] == "Catalog" and has_pred(e, "http://xmlns.com/foaf/0.1/homePage"): add(e, "P-HOMEPAGE", "foaf:homePage")
        if e["cls"] == "DataService" and (e["title"].strip(" :") == "Accessing" or "\n" in " ".join(
                o["value"] for o in vals_of(e, DCT + "title")) or e["title"].startswith("Accessing:") and len(e["title"]) <= 11):
            add(e, "P-BLANKTITLE", "templated/blank title")
        if e["cls"] == "Dataset" and not has_pred(e, DCAT + "distribution"): add(e, "P-NODIST", "no dcat:distribution")
        if e["title"] in ("ERKNet catalog", "European Rare Kidney Disease Registry", "ERKReg") and e["family"] == "EJPRD-wp13": add(e, "P-ERK3", "ERKReg modelled as Catalog + Dataset + PatientRegistry")
        ident = []
        for p in (DCT + "isPartOf", DCT + "conformsTo", FDPO + "metadataIdentifier"):
            for o in vals_of(e, p):
                if o["type"] == "uri" and o["value"].split("/")[2] != e["host"] and e["family"] == "EURO-NMD":
                    ident.append(S._short(p) + " -> " + o["value"].split("/")[2]); break
        if ident: add(e, "P-IDENTITY", "; ".join(ident))
        langs = [o["value"] for o in vals_of(e, DCT + "language")]
        if any(l != "http://id.loc.gov/vocabulary/iso639-1/en" for l in langs): add(e, "P-LANGVAR", "; ".join(sorted(set(l for l in langs if l != "http://id.loc.gov/vocabulary/iso639-1/en"))))
        if e["cls"] == "PatientRegistry": add(e, "P-NOVP", "no ejprd:vpConnection") if not has_pred(e, EJP + "vpConnection") else None
        # not governed by HealthRI
        if is_root: add(e, "N-ROOT", "FDP root: no HealthRI schema")
        if e["cls"] == "PatientRegistry": add(e, "N-REG", "ejp:PatientRegistry: no HealthRI schema")
    merged = OrderedDict()
    for r in out:
        k = (r["eid"], r["key"])
        if k in merged:
            if r["detail"] and r["detail"] not in merged[k]["detail"]: merged[k]["detail"] += "; " + r["detail"]
        else: merged[k] = dict(r)
    return list(merged.values())


if __name__ == "__main__":
    ents = load_entries()
    sh = run_shapes(ents)
    de = detectors(ents)
    from collections import Counter
    c = Counter((r["target"], r["cls"], r["req"], r["group"]) for r in sh)
    for k, n in sorted(c.items()): print(n, k)
    print("---- practice")
    for k, n in sorted(Counter(r["key"] for r in de).items()): print(n, k)
    print(len(ents), "entries;", len(sh), "shape instances;", len(de), "detector instances")
