#!/usr/bin/env python3
"""
Builds the ERDERA vs Health-RI report from the SHACL shapes themselves.

Reads  ../ERDERA_Base/Schemas/*.shacl  (the ERDERA schema as installed by do_erdera_configuration.rb)
and    ../HealthRI/*.ttl               (Health-RI v2.1.0 FDP bundles),
fills  ERDERA_vs_HealthRI.template.md  (the hand-written text) with generated tables, and writes
       ../ERDERA_vs_HealthRI_report.md, ../ERDERA_vs_HealthRI_report.html, ../ERDERA_vs_HealthRI_comparison.csv

Each record type is compared with the union of the shapes the FDP applies to it: those targeting its own
class and its parent schemas' classes (e.g. an ERDERA Biobank is ejp:Biobank + dcat:Dataset + dcat:Resource).
Cardinalities of several shapes on one path are combined (largest minimum, smallest maximum).

Needs: rdflib, markdown.   Usage: python3 build_erdera_vs_healthri_report.py [YYYY-MM-DD]
In Docker: docker run --rm -v "$PWD/..":/w -w /w/report-tools python:3.13-alpine \
             sh -c "pip install -q rdflib markdown && python build_erdera_vs_healthri_report.py"
"""
import csv
import datetime
import glob
import os
import re
import sys

import markdown
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
DATE = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()

SH = Namespace("http://www.w3.org/ns/shacl#")
DCAT = Namespace("http://www.w3.org/ns/dcat#")
EJP = Namespace("https://w3id.org/ejp-rd/vocabulary#")
PFX = {
    "dcat": "http://www.w3.org/ns/dcat#", "dct": "http://purl.org/dc/terms/", "foaf": "http://xmlns.com/foaf/0.1/",
    "vcard": "http://www.w3.org/2006/vcard/ns#", "xsd": "http://www.w3.org/2001/XMLSchema#",
    "ejp": "https://w3id.org/ejp-rd/vocabulary#", "healthdcatap": "http://healthdataportal.eu/ns/health#",
    "dcatap": "http://data.europa.eu/r5r/", "adms": "http://www.w3.org/ns/adms#", "dpv": "https://w3id.org/dpv#",
    "odrl": "http://www.w3.org/ns/odrl/2/", "prov": "http://www.w3.org/ns/prov#", "dqv": "http://www.w3.org/ns/dqv#",
    "spdx": "http://spdx.org/rdf/terms#", "edam": "http://edamontology.org/",
    "hri": "https://w3id.org/health-ri/metadata-vocabulary#", "schema": "https://schema.org/",
    "hc": "https://hdeu-dcat.data.health.europa.eu/resource/authority/healthcategories/",
    "accessright": "http://publications.europa.eu/resource/authority/access-right/",
    "wd": "http://www.wikidata.org/entity/", "nuts": "http://data.europa.eu/nuts/code/",
}


def q(term):
    s = str(term)
    for p, n in sorted(PFX.items(), key=lambda kv: -len(kv[1])):
        if s.startswith(n):
            return f"{p}:{s[len(n):]}"
    return f"<{s}>"


def load(pattern):
    g = Graph()
    for f in sorted(glob.glob(pattern)):
        g.parse(f, format="turtle")
    return g


def members(g, node):
    return list(Collection(g, node))


def constraints(g, ps):
    c = {"min": 0, "max": None, "kind": set(), "dt": set(), "in": None, "has": set(), "node": set(), "pat": set()}
    v = g.value(ps, SH.minCount)
    c["min"] = int(v) if v is not None else 0
    v = g.value(ps, SH.maxCount)
    c["max"] = int(v) if v is not None else None
    c["kind"] = {str(k).split("#")[-1] for k in g.objects(ps, SH.nodeKind)}
    c["dt"] = {q(d) for d in g.objects(ps, SH.datatype)}
    for o in g.objects(ps, SH["in"]):
        c["in"] = [f'"{x}"' if isinstance(x, Literal) else q(x) for x in members(g, o)]
    c["has"] = {f'"{h}"' if isinstance(h, Literal) else q(h) for h in g.objects(ps, SH.hasValue)}
    c["node"] = {str(n) for n in g.objects(ps, SH.node)}
    c["pat"] = {str(p) for p in g.objects(ps, SH.pattern)}
    return c


def combine(a, b):
    m = dict(a)
    m["min"] = max(a["min"], b["min"])
    m["max"] = b["max"] if a["max"] is None else (a["max"] if b["max"] is None else min(a["max"], b["max"]))
    for k in ("kind", "dt", "has", "node", "pat"):
        m[k] = a[k] | b[k]
    m["in"] = b["in"] if a["in"] is None else (a["in"] if b["in"] is None else [x for x in a["in"] if x in b["in"]])
    return m


def properties(g, classes=None, shape=None):
    shapes = [shape] if shape is not None else \
        [s for s in set(g.subjects(SH.targetClass, None)) if set(g.objects(s, SH.targetClass)) & classes]
    out = {}
    for ns in shapes:
        for ps in g.objects(ns, SH.property):
            path = g.value(ps, SH.path)
            if isinstance(path, URIRef):
                c = constraints(g, ps)
                out[path] = combine(out[path], c) if path in out else c
    return out


def node_shape(g, local_name):
    return next(s for s in g.subjects(None, SH.NodeShape) if str(s).endswith(local_name))


def card(c):
    return "—" if c is None else f"{c['min']}..{c['max'] if c['max'] is not None else '*'}"


def status(e, h, has_counterpart):
    if not has_counterpart or h is None:
        return "ERDERA only"
    if e is None:
        return "Health-RI requires" if h["min"] > 0 else "Health-RI only (optional)"
    maxes = [x for x in (e["max"], h["max"]) if x is not None]
    if maxes and max(e["min"], h["min"]) > min(maxes):
        return "CONFLICT"
    if h["min"] > 0 and e["min"] == 0:
        return "Health-RI requires"
    if (e["max"] or 10 ** 9) > (h["max"] or 10 ** 9):
        return "Difference"
    return "Aligned"


# Hand-written notes, keyed by (record type, property). Generated value notes are added after them.
NOTES = {
    ("Catalog", "foaf:homepage"): "Was foaf:homePage (not a FOAF term, from the standard FDP Catalog shape) "
                                  "until " + DATE + ".",
    ("Catalog", "dcat:theme"): "Health-RI has no theme or keyword on a Catalog (only dcat:themeTaxonomy).",
    ("Catalog", "dcat:keyword"): "See dcat:theme.",
    ("*", "ejp:vpConnection"): "Virtual Platform flag: makes the record discoverable in the VP. An ERDERA extension, kept.",
    ("*", "dcat:landingPage"): "The \"About Page\"; the Virtual Platform shows it as the resource's homepage.",
    ("*", "dct:accessRights"): None,  # per type below
    ("Dataset", "dct:accessRights"): "Health-RI requires one of three EU access-right terms (PUBLIC, RESTRICTED, "
                                     "NON_PUBLIC). ERDERA's form asks for an access-rights document instead (§4).",
    ("Data Service", "dct:accessRights"): "Health-RI requires a value; any IRI.",
    ("Dataset", "dct:creator"): "At least one agent, with the same details as a publisher (name, email, identifier, "
                                "homepage).",
    ("Dataset", "dcatap:applicableLegislation"): "The legislation that applies, as an ELI IRI, e.g. the EHDS Regulation.",
    ("*", "dct:identifier"): None,
    ("Dataset", "dct:identifier"): "Health-RI requires one (it could simply be the record's own IRI).",
    ("Data Service", "dct:identifier"): "Health-RI requires one (it could simply be the record's own IRI).",
    ("Dataset", "dct:license"): "Health-RI puts the licence on the Distribution, not the Dataset.",
    ("Dataset", "healthdcatap:healthCategory"): "From HealthDCAT-AP, which requires it; Health-RI v2.1.0 does not have it "
                                                "yet. Optional on Dataset, mandatory on Biobank and Patient Registry.",
    ("Dataset", "healthdcatap:healthTheme"): "Any IRI; Wikidata is suggested. Mandatory, with rare disease (Q55789681), "
                                             "on Biobank and Patient Registry.",
    ("Data Service", "dcat:endpointURL"): "The address of the service itself.",
    ("Data Service", "dcat:endpointDescription"): "e.g. an OpenAPI document or a SPARQL service description.",
    ("Data Service", "dct:type"): "Mandatory: the Virtual Platform lists only Data Services that have a type "
                                  "(an EDAM operation).",
    ("Distribution", "dcat:accessURL"): "ERDERA allows several, as a fail-over (a deliberate choice); Health-RI "
                                        "allows one. A Distribution with two fails Health-RI.",
    ("Distribution", "dcat:downloadURL"): "As for dcat:accessURL: a Distribution with two fails Health-RI.",
    ("Publisher / creator", "dcat:landingPage"): "The organisation's web address. Health-RI uses foaf:homepage for "
                                                 "the same thing. Open point (§4).",
    ("Publisher / creator", "foaf:homepage"): "ERDERA records this as dcat:landingPage (§4).",
    ("Publisher / creator", "foaf:mbox"): "An email address, as a mailto: IRI.",
    ("Publisher / creator", "dct:identifier"): "e.g. a ROR ID for an organisation.",
    ("Publisher / creator", "dct:description"): "Health-RI's agent has no description.",
    ("Contact point", "vcard:hasEmail"): "An email address, as a mailto: IRI. ERDERA's contact point has only a web "
                                         "address.",
    ("Contact point", "vcard:hasURL"): "Same property in both since " + DATE + " (ERDERA used vcard:url before).",
    ("Biobank", "ejp:populationCoverage"): "National, International, Regional or European. Health-RI has "
                                           "healthdcatap:populationCoverage (free text) for the same idea.",
    ("Patient Registry", "ejp:populationCoverage"): "National, International, Regional or European. Health-RI has "
                                                    "healthdcatap:populationCoverage (free text) for the same idea.",
}
STRUCTURED = {"Publisher / creator": ("dct:publisher", "dct:creator"), "Contact point": ("dcat:contactPoint",)}


def value_notes(typ, path, e, h):
    notes = []
    if path in STRUCTURED["Publisher / creator"]:
        notes.append("Value: see Publisher / creator.")
    if path in STRUCTURED["Contact point"]:
        notes.append("Value: see Contact point.")
    if h and any("[+-]" in p or "Z|" in p for p in h["pat"]):
        notes.append("Health-RI: a full timestamp with a timezone (§4).")
    if e and e["in"] is not None and typ not in ("Publisher / creator",) and path != "ejp:vpConnection":
        if len(e["in"]) > 6:
            notes.append(f"ERDERA: one of {len(e['in'])} listed values.")
        elif path != "ejp:populationCoverage":
            notes.append("ERDERA: one of " + ", ".join(e["in"]) + ".")
    if e and e["has"]:
        notes.append("ERDERA: must include " + ", ".join(sorted(e["has"])) + ".")
    if e and h and e["max"] == 1 and h["max"] is None and path in ("dct:title", "dct:description"):
        notes.append("ERDERA allows one value; Health-RI one per language.")
    return notes


def note_for(typ, path, e, h):
    key = (typ, path) if (typ, path) in NOTES else ("*", path)
    hand = NOTES.get(key)
    if hand is None and typ in ("Biobank", "Patient Registry") and ("Dataset", path) in NOTES:
        hand = NOTES[("Dataset", path)]
    return " ".join(([hand] if hand else []) + value_notes(typ, path, e, h))


E = load(os.path.join(BASE, "ERDERA_Base/Schemas/*.shacl"))
H = load(os.path.join(BASE, "HealthRI/*.ttl"))
TYPES = [
    ("Catalog", properties(E, {DCAT.Catalog, DCAT.Resource}), properties(H, {DCAT.Catalog, DCAT.Resource})),
    ("Dataset", properties(E, {DCAT.Dataset, DCAT.Resource}), properties(H, {DCAT.Dataset, DCAT.Resource})),
    ("Biobank", properties(E, {EJP.Biobank, DCAT.Dataset, DCAT.Resource}), properties(H, {DCAT.Dataset, DCAT.Resource})),
    ("Patient Registry", properties(E, {EJP.PatientRegistry, DCAT.Dataset, DCAT.Resource}),
     properties(H, {DCAT.Dataset, DCAT.Resource})),
    ("Guideline", properties(E, {EJP.Guideline, DCAT.Resource}), None),
    ("Data Service", properties(E, {DCAT.DataService, DCAT.Resource}),
     properties(H, {DCAT.DataService, DCAT.Resource})),
    ("Distribution", properties(E, {DCAT.Distribution}), properties(H, {DCAT.Distribution})),
    ("Publisher / creator", properties(E, shape=node_shape(E, "OrgShape")), properties(H, shape=node_shape(H, "AgentShape"))),
    ("Contact point", properties(E, shape=node_shape(E, "AgentShape")), properties(H, shape=node_shape(H, "KindShape"))),
]

rows = []
for typ, e_props, h_props in TYPES:
    for p in sorted(set(e_props) | set(h_props or {}), key=q):
        path = q(p)
        e, h = e_props.get(p), (h_props or {}).get(p)
        rows.append({"type": typ, "path": path, "erdera": card(e), "healthri": card(h),
                     "status": status(e, h, h_props is not None), "notes": note_for(typ, path, e, h), "_e": e})

conflicts = [r for r in rows if r["status"] == "CONFLICT"]
if conflicts:
    sys.exit("Conflicting rules found, report not written: " + "; ".join(f"{r['type']} {r['path']}" for r in conflicts))

ORDER = {"Health-RI requires": 0, "Difference": 1, "Aligned": 2, "ERDERA only": 3, "Health-RI only (optional)": 4}


def table(rs):
    out = ["| Property | ERDERA | Health-RI | Status | Notes |", "|---|---|---|---|---|"]
    for r in sorted(rs, key=lambda r: (ORDER[r["status"]], r["path"])):
        out.append(f"| `{r['path']}` | {r['erdera']} | {r['healthri']} | {r['status']} | {r['notes']} |")
    return "\n".join(out)


def optional_list(typ):
    names = [f"`{r['path']}`" for r in rows if r["type"] == typ and r["status"] == "Health-RI only (optional)"]
    if not names:
        return ""
    return f"\n\nOptional in Health-RI, not offered by ERDERA ({len(names)}): " + ", ".join(names) + "."


sections = []
n = 0
for typ, title, intro in [
    ("Catalog", "Catalog", ""),
    ("Dataset", "Dataset", ""),
    ("Biobank", "Biobank and Patient Registry",
     "Biobank and Patient Registry records are Datasets, so the Dataset table applies to them. This table lists only "
     "what differs from a Dataset; Biobank and Patient Registry are identical apart from their class."),
    ("Data Service", "Data Service", ""),
    ("Distribution", "Distribution", ""),
    ("Publisher / creator", "Publisher / creator",
     "ERDERA: the organisation shape used for `dct:publisher`. Health-RI: the agent shape used for `dct:publisher` "
     "and `dct:creator`."),
    ("Contact point", "Contact point", "ERDERA: the contact shape (`vcard:Agent`). Health-RI: the vCard Kind shape."),
]:
    n += 1
    if typ == "Biobank":
        base = {r["path"]: r for r in rows if r["type"] == "Dataset"}
        rs = [r for r in rows if r["type"] == "Biobank" and r["status"] != "Health-RI only (optional)"
              and (r["path"] not in base or (r["erdera"], r["notes"]) != (base[r["path"]]["erdera"], base[r["path"]]["notes"]))]
        body = table(rs)
    else:
        body = table([r for r in rows if r["type"] == typ and r["status"] != "Health-RI only (optional)"]) + optional_list(typ)
    sections.append(f"### 5.{n} {title}\n\n" + (intro + "\n\n" if intro else "") + body)
sections.append(f"### 5.{n + 1} Guideline\n\nAn ERDERA-only record type with no Health-RI equivalent. It has the "
                "ERDERA Resource properties (as in the Catalog table, apart from the Catalog homepage) and nothing else.")

gaps = [r for r in rows if r["status"] == "Health-RI requires" and r["type"] not in ("Biobank", "Patient Registry")]
gap_rows = ["| Record type | Property | ERDERA | Health-RI | What is needed |", "|---|---|---|---|---|"]
for r in gaps:
    typ = "Dataset (incl. Biobank, Patient Registry)" if r["type"] == "Dataset" else r["type"]
    gap_rows.append(f"| {typ} | `{r['path']}` | {r['erdera']} | {r['healthri']} | {r['notes']} |")

with open(os.path.join(HERE, "ERDERA_vs_HealthRI.template.md")) as f:
    md = f.read()
md = (md.replace("{{DATE}}", DATE).replace("{{GAP_COUNT}}", str(len(gaps)))
        .replace("{{GAP_TABLE}}", "\n".join(gap_rows)).replace("{{PROPERTY_TABLES}}", "\n\n".join(sections)))
left = re.findall(r"\{\{[A-Z_]+\}\}", md)
if left:
    sys.exit(f"Unfilled placeholders: {left}")
with open(os.path.join(BASE, "ERDERA_vs_HealthRI_report.md"), "w") as f:
    f.write(md)

with open(os.path.join(BASE, "ERDERA_vs_HealthRI_comparison.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Record type", "Property", "ERDERA cardinality", "Health-RI cardinality", "Status", "Notes"])
    for r in rows:
        w.writerow([r["type"], r["path"], r["erdera"], r["healthri"], r["status"], r["notes"]])

html = markdown.markdown(md, extensions=["tables"])
html = html.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
html = re.sub(r"<p><em>(Generated .*?)</em></p>\s*$", r"<footer><p>\1</p></footer>", html, flags=re.S)
with open(os.path.join(HERE, "page_head.html")) as f:
    head = f.read().replace("{{TITLE}}", "ERDERA vs Health-RI")
with open(os.path.join(BASE, "ERDERA_vs_HealthRI_report.html"), "w") as f:
    f.write(head + "<main>\n" + html + "\n</main>\n</body>\n</html>\n")

print(f"{len(rows)} rows, {len(gaps)} Health-RI requirements ERDERA does not ask for, 0 conflicts")
