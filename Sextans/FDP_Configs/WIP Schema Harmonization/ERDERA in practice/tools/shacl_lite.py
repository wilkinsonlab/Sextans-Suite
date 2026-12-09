#!/usr/bin/env python3
"""shacl_lite: a deliberately small SHACL subset engine (stdlib only).  NOT a general SHACL implementation.

Parses the Turtle subset used by the ERDERA Base and Health-RI shape files (prefixes, <iri>, pfx:name, "str"@lang,
"str"^^dt, numbers, true/false, `a`, [ blank nodes ], ( lists ), ; and , separators, # comments) and validates
SPARQL-JSON-style triples (as stored in data/index-snapshot.json.gz) against it.

Supported shape constraints:  sh:targetClass, sh:property, sh:path (plain IRI), sh:node,
  sh:nodeKind (IRI/Literal/BlankNode/BlankNodeOrIRI/IRIOrLiteral/BlankNodeOrLiteral), sh:datatype,
  sh:minCount, sh:maxCount, sh:pattern, sh:uniqueLang, sh:in, sh:hasValue.
Ignored on purpose (annotation only): sh:name, sh:description, sh:order, sh:defaultValue, sh:severity, sh:message,
  dash:*, rdfs:*, owl:*, dct:description.
ANYTHING ELSE under the sh: namespace raises UnsupportedConstraint, so nothing is silently skipped.

Semantics notes: sh:node is applied to each value node of the property; no RDFS/OWL inference; sh:datatype
xsd:string is satisfied only by plain (non-language) literals; language-tagged literals are rdf:langString.
Where this differs from pySHACL, pySHACL wins; use it if you can install it.
"""
import re

SH = "http://www.w3.org/ns/shacl#"
RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
XSD = "http://www.w3.org/2001/XMLSchema#"
IGNORED_SH = {"name", "description", "order", "defaultValue", "severity", "message", "group"}
SUPPORTED_SH = {"targetClass", "property", "path", "node", "nodeKind", "datatype", "minCount", "maxCount",
                "pattern", "uniqueLang", "in", "hasValue", "NodeShape", "PropertyShape"}


class UnsupportedConstraint(Exception):
    pass


class TurtleError(Exception):
    pass


# ----------------------------------------------------------------------------- parsing
TOKEN = re.compile(r'''
    (?P<ws>\s+|\#[^\n]*)
  | (?P<iri><[^>\s]*>)
  | (?P<str>"(?:[^"\\]|\\.)*")
  | (?P<lang>@[A-Za-z]+(?:-[A-Za-z0-9]+)*)
  | (?P<dt>\^\^)
  | (?P<pn>[A-Za-z_][\w.\-]*:[^\s;,\]\)\[\(]*|:[^\s;,\]\)\[\(]*)
  | (?P<num>[+-]?\d+(?:\.\d+)?)
  | (?P<punct>[\[\](){};,.])
  | (?P<kw>[A-Za-z]+)
''', re.X)


def _unescape(s):
    return (s.replace('\\"', '"').replace("\\\\", "\\").replace("\\n", "\n").replace("\\t", "\t"))


class Graph:
    def __init__(self):
        self.t = []          # (s, p, o)  terms are tuples: ('iri',v) ('bnode',v) ('lit',v,lang,dt)
        self.bn = 0

    def by_subject(self):
        d = {}
        for s, p, o in self.t:
            d.setdefault(s, []).append((p, o))
        return d


def parse_turtle(text, name="<ttl>"):
    prefixes = {}
    # prefix / base directives first (single-line in these files)
    def pfx(m):
        prefixes[m.group(1)] = m.group(2)
        return ""
    text = re.sub(r'@prefix\s+([A-Za-z0-9_\-]*):\s*<([^>]*)>\s*\.', pfx, text)
    toks = []
    pos = 0
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise TurtleError("%s: cannot tokenise at ...%r" % (name, text[pos:pos + 40]))
        pos = m.end()
        k = m.lastgroup
        if k == "ws":
            continue
        v = m.group(k)
        # a prefixed name swallowing a statement-ending '.'
        if k == "pn" and v.endswith(".") and not v.endswith(".."):
            toks.append(("pn", v[:-1])); toks.append(("punct", ".")); continue
        toks.append((k, v))
    g = Graph()
    i = 0

    def expand(pn):
        p, _, local = pn.partition(":")
        if p not in prefixes:
            raise TurtleError("%s: undeclared prefix %r" % (name, p))
        return prefixes[p] + local

    def term(i):
        k, v = toks[i]
        if k == "iri":
            return ("iri", v[1:-1]), i + 1
        if k == "pn":
            return ("iri", expand(v)), i + 1
        if k == "kw":
            if v == "a": return ("iri", RDF_TYPE), i + 1
            if v in ("true", "false"): return ("lit", v, None, XSD + "boolean"), i + 1
            raise TurtleError("%s: unexpected keyword %r" % (name, v))
        if k == "num":
            return ("lit", v, None, XSD + ("decimal" if "." in v else "integer")), i + 1
        if k == "str":
            val = _unescape(v[1:-1]); lang = dt = None
            if i + 1 < len(toks) and toks[i + 1][0] == "lang":
                lang = toks[i + 1][1][1:]; i += 1
            elif i + 1 < len(toks) and toks[i + 1][0] == "dt":
                d, i2 = term(i + 2); dt = d[1]; i = i2 - 1
            return ("lit", val, lang, dt), i + 1
        if v == "[":
            g.bn += 1; b = ("bnode", "b%d" % g.bn); i += 1
            if toks[i][1] != "]":
                i = pred_obj_list(b, i)
            if toks[i][1] != "]": raise TurtleError("%s: expected ]" % name)
            return b, i + 1
        if v == "(":
            items = []; i += 1
            while toks[i][1] != ")":
                t, i = term(i); items.append(t)
            return ("list", tuple(items)), i + 1
        raise TurtleError("%s: unexpected token %r" % (name, toks[i]))

    def pred_obj_list(s, i):
        while True:
            p, i = term(i)
            while True:
                o, i = term(i)
                g.t.append((s, p[1], o))
                if toks[i] == ("punct", ","): i += 1; continue
                break
            if toks[i] == ("punct", ";"):
                i += 1
                while toks[i] == ("punct", ";"): i += 1
                if toks[i][1] in (".", "]"): return i
                continue
            return i

    while i < len(toks):
        s, i = term(i)
        i = pred_obj_list(s, i)
        if toks[i] != ("punct", "."):
            raise TurtleError("%s: expected '.' but found %r (statement for %r)" % (name, toks[i], s))
        i += 1
    return g


# ----------------------------------------------------------------------------- shapes
class PropShape:
    def __init__(self, iri):
        self.iri = iri; self.path = None; self.c = {}


def load_shapes(g):
    """-> (node_shapes {iri: {'targets': [classIRI], 'props': [PropShape]}}, all_shapes {iri: same})"""
    subj = g.by_subject()
    shapes = {}

    def build_prop(node):
        ps = PropShape(node[1])
        for p, o in subj.get(node, []):
            if p == SH + "path":
                if o[0] != "iri": raise UnsupportedConstraint("complex sh:path on %s" % (node,))
                ps.path = o[1]
            elif p.startswith(SH):
                n = p[len(SH):]
                if n in IGNORED_SH: continue
                if n not in SUPPORTED_SH: raise UnsupportedConstraint("sh:%s on %s" % (n, node[1]))
                ps.c.setdefault(n, []).append(o)
        return ps

    for s, entries in subj.items():
        if s[0] == "iri" and any(p == SH + "targetClass" or (p == RDF_TYPE and o == ("iri", SH + "NodeShape")) for p, o in entries):
            ns = {"iri": s[1], "targets": [], "props": []}
            for p, o in entries:
                if p == SH + "targetClass": ns["targets"].append(o[1])
                elif p == SH + "property": ns["props"].append(build_prop(o))
                elif p.startswith(SH) and p[len(SH):] not in IGNORED_SH | SUPPORTED_SH:
                    raise UnsupportedConstraint("node-level sh:%s on %s" % (p[len(SH):], s[1]))
            shapes[s[1]] = ns
    return shapes


# ----------------------------------------------------------------------------- validation
def _kind_ok(kind, o):
    t = o["type"]
    return {"IRI": t == "uri", "Literal": t == "literal", "BlankNode": t == "bnode",
            "BlankNodeOrIRI": t in ("bnode", "uri"), "IRIOrLiteral": t in ("uri", "literal"),
            "BlankNodeOrLiteral": t in ("bnode", "literal")}[kind]


def _lex(o): return o["value"]


def check_prop(ps, values, shapes, by_s, depth=0):
    """-> list of failure labels (strings)."""
    f = []
    c = ps.c
    mn = int(c["minCount"][0][1]) if "minCount" in c else 0
    mx = int(c["maxCount"][0][1]) if "maxCount" in c else None
    if len(values) < mn: f.append("missing" if not values else "too-few")
    if mx is not None and len(values) > mx: f.append("too-many")
    for k in c.get("nodeKind", []):
        kind = k[1].replace(SH, "")
        if any(not _kind_ok(kind, v) for v in values): f.append("nodeKind:" + kind)
    for d in c.get("datatype", []):
        dt = d[1]
        def ok(v):
            if v["type"] != "literal": return False
            if "xml:lang" in v: return False
            have = v.get("datatype", XSD + "string")
            return have == dt
        if any(not ok(v) for v in values): f.append("datatype:" + dt.replace(XSD, "xsd:"))
    for pat in c.get("pattern", []):
        rx = re.compile(pat[1])
        if any(not rx.search(_lex(v)) for v in values): f.append("pattern")
    if c.get("uniqueLang") and c["uniqueLang"][0][1] == "true":
        langs = [v.get("xml:lang") for v in values if v.get("xml:lang")]
        if len(langs) != len(set(langs)): f.append("uniqueLang")
    for lst in c.get("in", []):
        allowed = {("uri" if t[0] == "iri" else "literal", t[1]) for t in lst[1]}
        if any((v["type"], _lex(v)) not in allowed for v in values): f.append("not-in-list")
    for hv in c.get("hasValue", []):
        want = ("uri" if hv[0] == "iri" else "literal", hv[1])
        if not any((v["type"], _lex(v)) == want for v in values): f.append("no-required-value")
    for n in c.get("node", []):
        sub = shapes.get(n[1])
        if sub is None: raise UnsupportedConstraint("sh:node refers to unknown shape %s" % n[1])
        if depth > 4: continue
        for v in values:
            for lab, _ in validate_node(v["value"], sub, shapes, by_s, depth + 1):
                f.append("node:" + lab)
    return f


def validate_node(focus, shape, shapes, by_s, depth=0):
    """-> list of (label, failures) for property shapes that fail; label = short path name."""
    out = []
    for ps in shape["props"]:
        vals = [o for p, o in by_s.get(focus, []) if p == ps.path]
        fails = check_prop(ps, vals, shapes, by_s, depth)
        if fails:
            out.append((_short(ps.path) + (":" + ",".join(sorted(set(fails))) if fails else ""), fails))
    return out


def _short(iri):
    for a, b in [("http://purl.org/dc/terms/", "dct:"), ("http://www.w3.org/ns/dcat#", "dcat:"), ("http://xmlns.com/foaf/0.1/", "foaf:"),
                 ("http://www.w3.org/2006/vcard/ns#", "vcard:"), ("http://data.europa.eu/r5r/", "dcatap:"),
                 ("http://www.w3.org/ns/adms#", "adms:"), ("http://www.w3.org/ns/prov#", "prov:"),
                 ("http://healthdataportal.eu/ns/health#", "healthdcatap:"), ("https://w3id.org/ejp-rd/vocabulary#", "ejp:"),
                 ("http://data.europa.eu/healthdcat-ap#", "healthdcatap(base-ns):"), ("http://www.w3.org/2000/01/rdf-schema#", "rdfs:"),
                 ("https://w3id.org/dpv#", "dpv:"), ("http://purl.org/spar/datacite/", "datacite:"), ("http://www.w3.org/ns/odrl/2/", "odrl:")]:
        if iri.startswith(a): return b + iri[len(a):]
    return iri


def entry_types(by_s, uri):
    return {o["value"] for p, o in by_s.get(uri, []) if p == RDF_TYPE}


def index_by_subject(triples):
    d = {}
    for t in triples:
        d.setdefault(t["s"]["value"], []).append((t["p"]["value"], t["o"]))
    return d
