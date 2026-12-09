#!/usr/bin/env python3
"""Validate the harvested ERDERA FDP metadata against a shape set, using shacl_lite.py (stdlib only).

Usage:  python3 compare_shapes.py healthri|base [datadir]

  healthri : ../HealthRI/FairDataPointShape/{Catalog,Dataset,Distribution,DataService}.ttl  (each file is a
             self-contained bundle; the shape whose targetClass matches the entry's rdf:type is applied;
             Resource.ttl is an empty shape and adds nothing)
  base     : ../ERDERA Base/*.shacl, all loaded together (ResourceShape applies to every entry because every
             entry is a dcat:Resource).  distribution.shacl fails to parse (see Comparison doc), so
             Distributions get ResourceShape only here.

Output: datadir/<profile>_engine_conformance.csv  (class, requirement, entries, failing, failure_kinds, usage)
        where `usage` = number of entries in the class that use that exact predicate at all.
Entries with no applicable shape are reported as such (they cannot "fail", but they are not governed either).
"""
import csv, gzip, json, os, sys
from collections import Counter, defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shacl_lite as S

HERE = os.path.dirname(os.path.abspath(__file__))
HRI = os.path.join(HERE, "..", "..", "HealthRI", "FairDataPointShape")
BASE = os.path.join(HERE, "..", "..", "ERDERA Base")
DCAT = "http://www.w3.org/ns/dcat#"


def analysed_class(entry, by_s):
    types = {t["value"] for p, t in by_s.get(entry["uri"], []) if p == S.RDF_TYPE}
    if types & {"https://w3id.org/fdp/fdp-o#FAIRDataPoint", "https://w3id.org/fdp/fdp-o#FairDataPoint"}: return "FAIRDataPoint", types
    if "https://w3id.org/ejp-rd/vocabulary#PatientRegistry" in types: return "PatientRegistry", types
    return entry["type"], types


def survey_family(uri):
    for k, n in [("w3id.org/ejp-rd/fairdatapoints/wp13", "EJPRD-wp13"), ("w3id.org/simpathic", "SIMPATHIC"), ("fdp.wikipathways", "WikiPathways"),
                 ("euro-nmd", "EURO-NMD"), ("fdp.eatris", "EATRIS"), ("ega-archive", "EGA"), ("erdera.github.io", "ePROVIDE"), ("ciroco", "ciroco")]:
        if k in uri: return n
    return "other"


def load(profile):
    """-> list of (bundle_name, shapes dict) ; shapes dict iri -> node shape"""
    out = []
    if profile == "healthri":
        for f in ["Catalog", "Dataset", "Distribution", "DataService"]:
            p = os.path.join(HRI, f + ".ttl")
            out.append((f, S.load_shapes(S.parse_turtle(open(p).read(), f))))
    else:
        merged = {}
        for f in sorted(os.listdir(BASE)):
            if not f.endswith(".shacl"): continue
            try:
                g = S.parse_turtle(open(os.path.join(BASE, f)).read(), f)
            except S.TurtleError as e:
                print("NOTE: %s not loaded: %s" % (f, str(e)[:120])); continue
            for k, v in S.load_shapes(g).items():
                if k in merged:   # same IRI defined in two files (:AnnotationShape): identical, keep first
                    continue
                merged[k] = v
        out.append(("Base", merged))
    return out


def main():
    profile = sys.argv[1] if len(sys.argv) > 1 else "healthri"
    d = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "..", "data")
    snap = json.load(gzip.open(os.path.join(d, "index-snapshot.json.gz"), "rt"))
    bundles = load(profile)
    N = Counter(); governed = Counter(); clean = Counter()
    fails = defaultdict(Counter); usage = defaultdict(Counter); order = {}; per_entry = []
    for u, v in snap.items():
        by_s = S.index_by_subject(v["triples"])
        cls, types = analysed_class(v["entry"], by_s)
        N[cls] += 1
        applied = []
        for name, shapes in bundles:
            for iri, sh in shapes.items():
                if set(sh["targets"]) & types and sh["props"]:
                    # only top-level shapes of the entry: skip nested-only shape classes (Agent, Kind, ...)
                    applied.append((shapes, sh))
        if not applied:
            continue
        governed[cls] += 1
        had_fail = False; efail = []
        for shapes, sh in applied:
            for ps in sh["props"]:
                key = (cls, "%s:%s" % (sh["iri"].rsplit("/", 1)[-1].replace("Shape", ""), S._short(ps.path)))
                order.setdefault(key, len(order))
                vals = [o for p, o in by_s.get(u, []) if p == ps.path]
                if vals: usage[key][u] = 1
                f = S.check_prop(ps, vals, shapes, by_s)
                if f:
                    had_fail = True; efail.append(key[1])
                    fails[key]["__n"] += 1
                    for k in set(f): fails[key][k] += 1
        if not had_fail: clean[cls] += 1
        per_entry.append((u, v["entry"]["title"], cls, survey_family(u), len(efail), " | ".join(efail)))
    out = os.path.join(d, "%s_engine_conformance.csv" % profile)
    with open(out, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["class", "requirement", "entries_in_class", "failing", "failure_kinds", "entries_using_path"])
        for key, _ in sorted(order.items(), key=lambda x: x[1]):
            cls, req = key; fc = fails[key]
            w.writerow([cls, req, governed[cls], fc["__n"], "; ".join("%s:%d" % (k, n) for k, n in sorted(fc.items()) if k != "__n"), len(usage[key])])
        for cls in sorted(N):
            w.writerow([cls, "(entries with NO failing constraint)", N[cls], governed[cls] - clean[cls] if governed[cls] else "", "governed=%d/%d" % (governed[cls], N[cls]), ""])
    with open(os.path.join(d, "%s_engine_entries.csv" % profile), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["uri", "title", "class", "family", "failing_requirements", "which"])
        for r in sorted(per_entry, key=lambda r: (r[2], r[3], r[1])): w.writerow([r[0], " ".join(r[1].split()), r[2], r[3], r[4], r[5]])
    print(profile, {c: "governed %d/%d, fully conformant %d" % (governed[c], N[c], clean[c]) for c in sorted(N)})


if __name__ == "__main__":
    main()
