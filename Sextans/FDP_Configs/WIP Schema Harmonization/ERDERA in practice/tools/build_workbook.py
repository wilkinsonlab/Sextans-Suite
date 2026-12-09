#!/usr/bin/env python3
"""Build data/FDP_gap_register.xlsx : the strategy workbook (gap register, per-entry tracker, workload summary).

Stdlib only (writes the .xlsx XML directly; openpyxl is not available here).  Usage:
    python3 -I tools/build_workbook.py [out.xlsx]
Counts in the register / entries / workload sheets are FORMULAS over the 'Entry_issues' sheet, so editing or deleting
rows there (or filtering/annotating) updates everything.  Cached values are written too, so viewers that do not
recalculate still show numbers.  Verify with the skill's recalc.py (LibreOffice) after building.
"""
import os, re, sys, zipfile
from collections import Counter, defaultdict, OrderedDict
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import issue_data as D
import shacl_lite as S

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "data", "FDP_gap_register.xlsx")

# ------------------------------------------------------------------ vocabularies
FK_MECH = "Mechanical (derivable from existing data)"
FK_MAP = "Mapping (rule + human review)"
FK_ORG = "New information: per organisation (define once, link many)"
FK_REC = "New content: per record"
FK_POL = "Policy decision (one choice for all)"
FK_CFG = "Software / configuration (per FDP installation)"
FK_HYG = "Clean-up of existing data"
FK_SCOPE = "No schema: decide scope"
FK_MIX = "Mixed: mechanical for some records, new content for others"
FIXKINDS = [FK_CFG, FK_POL, FK_SCOPE, FK_MECH, FK_HYG, FK_MAP, FK_MIX, FK_ORG, FK_REC]
WAVE = {FK_CFG: "1 Decide first", FK_POL: "1 Decide first", FK_SCOPE: "1 Decide first", FK_MECH: "2 Easy edit", FK_HYG: "2 Easy edit",
        FK_MAP: "3 Map or define once", FK_MIX: "3 Map or define once", FK_ORG: "3 Map or define once", FK_REC: "4 Per-record content"}
CLASS_ORDER = ["Catalog", "Dataset", "Distribution", "DataService", "FAIRDataPoint", "PatientRegistry", "Various"]
TARGET_ORDER = ["HealthRI", "HealthRI (no schema)", "ERDERA Base", "Practice (hygiene)"]
FAMILIES = ["EJPRD-wp13", "SIMPATHIC", "EATRIS", "EURO-NMD", "WikiPathways", "ePROVIDE", "EGA", "ciroco"]

# (cls, req, group): (required by HealthRI, what practice does, fix kind, edit unit, note)
HRI = {
 ("Catalog", "dcat:contactPoint", "missing"): ("Contact point 1..1: node with vcard:hasEmail (mailto: IRI). Publisher picks the vcard:Kind subtype.", "No contact point at all", FK_ORG, "Per record (link a shared contact)", "Define each contact once and link it. 19 distinct contact labels exist across the whole Index."),
 ("Catalog", "dcat:contactPoint", "incomplete nested node"): ("Contact node must carry vcard:hasEmail (mailto: IRI)", "Has a contact (vcard:url or vcard:fn) but no e-mail", FK_ORG, "Per record (edit the contact node)", "Add the e-mail to the existing contact."),
 ("Catalog", "dct:creator", "incomplete nested node"): ("Optional; if present it must be an Agent: dct:identifier, foaf:homepage, foaf:mbox (mailto:), foaf:name", "Creator is an organisation with a name only (legacy generator, 3 'EJP WP13 Data Services Catalog')", FK_ORG, "Per record", "Either complete the agent or remove the optional creator."),
 ("Catalog", "dct:description", "missing"): ("Description 1..* (literal)", "No description (3 'EJP WP13 Data Services Catalog' + WikiPathways)", FK_REC, "Per record", "Short free-text description."),
 ("Catalog", "dct:publisher", "incomplete nested node"): ("Publisher 1..1: Agent with dct:identifier, foaf:homepage, foaf:mbox (mailto: IRI), foaf:name", "Agent with a name only (EGA adds a landing page; ePROVIDE a homepage)", FK_ORG, "Per record (link a shared publisher)", "Define each publisher once (identifier, homepage, e-mail, name) and link."),
 ("Catalog", "dct:publisher", "missing"): ("Publisher 1..1 (Agent)", "No publisher (WikiPathways)", FK_ORG, "Per record", ""),
 ("Dataset", "dcat:contactPoint", "missing"): ("Contact point 1..1 with vcard:hasEmail", "No contact point", FK_ORG, "Per record (link a shared contact)", "See Catalog contact point."),
 ("Dataset", "dcat:contactPoint", "incomplete nested node"): ("Contact node must carry vcard:hasEmail", "Has contact (vcard:url / vcard:fn) but no e-mail", FK_ORG, "Per record", ""),
 ("Dataset", "dcat:keyword", "missing"): ("dcat:keyword 1..* (literal)", "No dcat:keyword", FK_MIX, "Per record", "8 of the 10 already have dct:keyword (copy it); 2 have no keywords at all."),
 ("Dataset", "dcat:theme", "missing"): ("dcat:theme 1..* (IRI)", "No theme (WikiPathways)", FK_REC, "Per record", "The shape's own default for Dataset theme is the EU data-theme HEAL."),
 ("Dataset", "dcatap:applicableLegislation", "missing"): ("dcatap:applicableLegislation 1..* (IRI); shape default = EHDS regulation http://data.europa.eu/eli/reg/2025/327/oj", "Not published anywhere", FK_POL, "Per record (same value everywhere)", "One policy decision, then one identical value to add to every Dataset."),
 ("Dataset", "dct:accessRights", "invalid value"): ("Exactly one of EU authority PUBLIC / RESTRICTED / NON_PUBLIC (IRI)", "Points to an in-graph dct:RightsStatement node, or an external page", FK_MAP, "Per record", "Map 'no access restriction' -> PUBLIC and 'Contact the owner/curator' -> RESTRICTED, then REVIEW (ERKReg says 'no restriction' but is flagged personalData)."),
 ("Dataset", "dct:accessRights", "missing"): ("dct:accessRights 1..1", "No access rights (WikiPathways, ePROVIDE)", FK_REC, "Per record", ""),
 ("Dataset", "dct:creator", "missing"): ("dct:creator 1..* (Agent: identifier, homepage, mbox, name)", "Not published anywhere", FK_ORG, "Per record (link a shared agent)", "Could default to the publisher; needs a policy decision."),
 ("Dataset", "dct:description", "missing"): ("Description 1..*", "No description (WikiPathways)", FK_REC, "Per record", ""),
 ("Dataset", "dct:identifier", "missing"): ("dct:identifier 1..1 (literal)", "Uses fdpo:metadataIdentifier (a datacite:Identifier node) instead", FK_MECH, "Per record", "Derive the literal from the record's own IRI / the identifier node."),
 ("Dataset", "dct:publisher", "incomplete nested node"): ("Publisher 1..1 Agent: dct:identifier, foaf:homepage, foaf:mbox, foaf:name", "Agent with a name only (ORCID IRIs for 5; a file:/// IRI for 2)", FK_ORG, "Per record (link a shared publisher)", "Most of the effort in the whole migration; see Workload sheet for distinct publishers."),
 ("Dataset", "dct:publisher", "missing"): ("Publisher 1..1", "No publisher (WikiPathways)", FK_ORG, "Per record", ""),
 ("Distribution", "dcat:accessURL", "missing"): ("dcat:accessURL 1..1 (IRI)", "No accessURL", FK_MIX, "Per record", "8 of the 12 have a downloadURL (copy it); the rest have no URL at all (WikiPathways GMT/GPML, one EURO-NMD, one EJPRD)."),
 ("Distribution", "dcat:byteSize", "invalid value"): ("xsd:nonNegativeInteger", "Plain literal without datatype", FK_MECH, "Per record", "Add the datatype."),
 ("Distribution", "dcat:mediaType", "invalid value"): ("Optional, but must be an IRI (IANA media-type IRI)", "Plain-text literal (e.g. 'application/json')", FK_MIX, "Per record", "28 well-formed values convert mechanically to IANA IRIs; 5 values are not media types ('xlsx' x2, 'RDF', 'relational data', 'plain/text') and need a human choice."),
 ("Distribution", "dct:issued", "invalid value"): ("xsd:dateTime with timezone, max 1", "ePROVIDE Distribution has an xsd:date plus a second dct:issued", FK_MECH, "Per record", "Keep one valid dateTime."),
 ("Distribution", "dct:issued", "too many values"): ("Max 1", "Two dct:issued values (ePROVIDE)", FK_MECH, "Per record", "Same record as above."),
 ("Distribution", "dct:modified", "invalid value"): ("xsd:dateTime with timezone, max 1", "ePROVIDE Distribution has an xsd:date plus a second dct:modified", FK_MECH, "Per record", ""),
 ("Distribution", "dct:modified", "too many values"): ("Max 1", "Two dct:modified values (ePROVIDE)", FK_MECH, "Per record", ""),
 ("Distribution", "dct:license", "missing"): ("dct:license 1..1 (IRI)", "No licence (the 4 WikiPathways Distributions)", FK_REC, "Per record", "WikiPathways publishes CC0 at FDP level; likely the same licence."),
 ("DataService", "dcat:contactPoint", "missing"): ("Contact point 1..1 with vcard:hasEmail", "No contact point", FK_ORG, "Per record (link a shared contact)", ""),
 ("DataService", "dcat:endpointDescription", "missing"): ("dcat:endpointDescription 1..1 (IRI of an OpenAPI/Swagger document)", "Not published", FK_REC, "Per record", "One OpenAPI/Swagger URL per service."),
 ("DataService", "dcat:endpointDescription", "invalid value"): ("IRI", "A literal ('Root endpoint for Metabolights API')", FK_REC, "Per record", "Replace with the OpenAPI document URL."),
 ("DataService", "dcat:theme", "missing"): ("dcat:theme 1..* (IRI)", "No theme", FK_MIX, "Per record", "A single default (e.g. EU data-theme HEAL) may be acceptable: policy decision."),
 ("DataService", "dct:creator", "incomplete nested node"): ("Optional Agent: identifier, homepage, mbox, name", "Creator = ejprarediseases.org with a name only (legacy generator)", FK_ORG, "Per record", "Complete once and link, or drop the optional creator."),
 ("DataService", "dct:description", "missing"): ("Description 1..*", "No description", FK_REC, "Per record", ""),
 ("DataService", "dct:identifier", "invalid value"): ("dct:identifier 1..1 as a literal", "An IRI (legacy generator)", FK_MECH, "Per record", "Convert the IRI to a literal."),
 ("DataService", "dct:identifier", "missing"): ("dct:identifier 1..1 (literal)", "Absent (Beacon, Metabolights)", FK_MECH, "Per record", "Derive from the record's own IRI."),
 ("DataService", "dct:modified", "invalid value"): ("xsd:dateTime matching the timezone pattern (…Z or ±hh:mm)", "'2023-05-22T16:15:48.761' (no timezone)", FK_MECH, "Per record", "Append Z (or the correct offset)."),
 ("DataService", "dct:publisher", "incomplete nested node"): ("Publisher 1..1 Agent: identifier, homepage, mbox, name", "Agent with a name only", FK_ORG, "Per record (link a shared publisher)", ""),
}
# practice / hygiene and not-governed issues:  key -> (title, required, practice, fixkind, unit, target, note)
PRAC = {
 "P-ROOT-DS": ("FDP root also typed dcat:DataService", "FDP root typed fdp-o:FAIRDataPoint only. HealthRI has no root schema; its DataService is a child of a Distribution (dcat:accessService)", "6 of 8 roots also carry dcat:DataService, so HealthRI's DataService shape would validate them as real services; the Index also files them under 'DataService'", FK_CFG, "Per FDP installation (+ edit the root record)", "HealthRI (no schema)", "Reference implementation ships FDP-O with fdp-o:MetadataService subclass of dcat:DataService (confirmed by the user); the user's configure script breaks that link, other installs do not. Ask each of the 6 owners which installer they used."),
 "N-ROOT": ("FDP root: no HealthRI schema", "(none)", "8 FDP roots; HealthRI's Properties.yaml defines 7 schemas and none is an FDP root", FK_SCOPE, "One-off decision", "HealthRI (no schema)", "Nothing to edit unless a root profile is agreed with Health-RI."),
 "N-REG": ("ejp:PatientRegistry: no HealthRI schema", "(none)", "1 entry (ERKReg), typed only dcat:Resource + ejp:PatientRegistry", FK_SCOPE, "One-off decision", "HealthRI (no schema)", "Decide whether registries are also typed dcat:Dataset (then the Dataset shape applies)."),
 "P-TYPO-FDP": ("rdf:type fdp-o:FairDataPoint (wrong case)", "fdp-o:FAIRDataPoint", "WikiPathways root uses FairDataPoint, which any rule on the correct IRI silently misses", FK_HYG, "Per record", "Practice (hygiene)", ""),
 "P-LEG-VP": ("Legacy purl.org/ejp-rd namespace triples", "https://w3id.org/ejp-rd/vocabulary# only", "vpConnection / personalData also published under http://purl.org/ejp-rd/vocabulary/ (16 vpConnection, 4 personalData); every vpConnection duplicate also has the modern triple", FK_HYG, "Per record", "Practice (hygiene)", "Delete the legacy triples: lossless for vpConnection. 2 Datasets use ONLY the legacy personalData: convert those."),
 "P-LEG-FDPO": ("Legacy rdf.biosemantics.org fdp-o issued/modified", "fdpo:metadataIssued/Modified (w3id.org namespace) and dct:", "3 Catalogs + 13 DataServices from an older generator carry the legacy pair in addition", FK_HYG, "Per record", "Practice (hygiene)", "Delete; the modern pair is already present."),
 "P-ACCSVC-DS": ("dcat:accessService on the DataService itself", "dcat:accessService belongs on a Distribution (HealthRI: DataService is a child of a Distribution)", "13 DataServices point it at a blank node that only repeats dcat:endpointURL", FK_HYG, "Per record", "Practice (hygiene)", "Delete the property and its blank node."),
 "P-LOWER-DS": ("Helper node typed dcat:dataService (lower-case d)", "dcat:DataService (a real class) or no node", "13 DataServices; the blank node behind dcat:accessService carries a class that does not exist", FK_HYG, "Per record", "Practice (hygiene)", "Disappears with P-ACCSVC-DS."),
 "P-LITBNODE": ("publisher / contactPoint serialised as a literal '_:…'", "Agent / contact node", "EATRIS Catalog: both values are the literal string '_:3459d4ed…' (blank-node serialisation bug in the FDP output)", FK_HYG, "Per record", "Practice (hygiene)", "Re-enter the publisher and contact so a real node is stored."),
 "P-FILEIRI": ("file:/// IRI in the graph", "A resolvable IRI", "2 Datasets (Huntington disease mRNA/transcriptomics): publisher IRI is file:///home/runner/work/…/fdp-populator/…", FK_HYG, "Per record", "Practice (hygiene)", "Artefact of the GitHub-Actions populator (relative IRI resolved against a file path)."),
 "P-TEST": ("Test data live in the Index (example.org values)", "No test resources in production", "'FDPP test catalog / dataset / distribution'", FK_POL, "Per record", "Practice (hygiene)", "Delete the 3 records, or keep as fixtures and exclude from analysis."),
 "P-MOJIBAKE": ("Double-encoded UTF-8 (e.g. 'Centre LÃ©on BÃ©rard')", "UTF-8 text", "2 publisher names (ERN EURACAN catalog, STARTER dataset)", FK_HYG, "Per record", "Practice (hygiene)", "Re-enter the name correctly."),
 "P-VER-DS": ("Dataset version in dct:hasVersion", "dcat:version 0..1 (literal)", "25 Datasets publish dct:hasVersion only; in HealthRI dcat:hasVersion is an IRI link to other versions, not a literal", FK_MECH, "Per record", "Practice (hygiene)", "Rename to dcat:version. Not a failure today because version is optional."),
 "P-VER-OTHER": ("dct:hasVersion on Catalog / Distribution / DataService / FDP / registry", "(HealthRI has no version property for these classes)", "67 records carry a literal version that HealthRI cannot express (extra properties are allowed)", FK_POL, "Per record", "Practice (hygiene)", "Decide: keep as an extra, convert to dcat:version, or drop."),
 "P-DCTKW": ("dct:keyword used (HealthRI/Base use dcat:keyword)", "dcat:keyword", "22 records; 6 also have identical dcat:keyword values; 16 have only dct:keyword", FK_MECH, "Per record", "Practice (hygiene)", "Copy to dcat:keyword and delete dct:keyword. Overlaps the Dataset/Catalog keyword issues."),
 "P-HOMEPAGE": ("foaf:homePage (HealthRI uses foaf:homepage)", "foaf:homepage", "8 Catalogs; invisible to HealthRI", FK_MECH, "Per record", "Practice (hygiene)", "Rename. ERDERA Base itself uses homePage: the Base and HealthRI disagree."),
 "P-BLANKTITLE": ("Templated / blank DataService title", "A meaningful title", "6 titles are literally 'Accessing: ' and one has embedded newlines", FK_REC, "Per record", "Practice (hygiene)", "Descriptions of the same records also read 'Access to  is made available through the…'."),
 "P-NODIST": ("Dataset with no dcat:distribution", "(neither schema requires a Distribution)", "11 Datasets (EJPRD 6, EATRIS 4, SIMPATHIC 1)", FK_POL, "One-off decision", "Practice (hygiene)", "Informational: HealthRI allows it. Decide whether such Datasets should exist as described-only resources."),
 "P-ERK3": ("Same registry modelled three ways", "One record per real-world registry", "ERKReg exists as Catalog 'ERKNet catalog', Dataset 'European Rare Kidney Disease Registry' and PatientRegistry 'ERKReg' with identical descriptions", FK_POL, "One-off decision", "Practice (hygiene)", "Choose the canonical record before migrating; edits multiply otherwise."),
 "P-IDENTITY": ("Static copy points at the original host's IRIs", "Self-consistent identity", "EURO-NMD records: isPartOf / conformsTo / metadataIdentifier still point at the Freiburg FDP while the entry is the Codeberg copy", FK_HYG, "Per record", "Practice (hygiene)", "Only matters if the static copy stays a registered source."),
 "P-LANGVAR": ("Language IRI not http://id.loc.gov/vocabulary/iso639-1/en", "One canonical language IRI", "14 records use https://, '…/en.html' or iso639-2 'eng' spellings (neither schema constrains the value)", FK_MECH, "Per record", "Practice (hygiene)", "Low priority: cosmetic unless consumers compare IRIs."),
 "P-NOVP": ("No ejprd:vpConnection", "ejprd:vpConnection (not in HealthRI)", "The PatientRegistry is the only entry without the VP flag", FK_POL, "Per record", "Practice (hygiene)", "Only relevant if the VP flag is kept."),
}
DEFAULT_REQ_LEVEL = {"missing": "Mandatory"}


def describe_ps(ps):
    if isinstance(ps, dict):   # hand-encoded Base Distribution constraint
        kind = {"I": "IRI", "L": "literal", None: ""}[ps["kind"]]
        bits = ["%s..%s" % (ps["mn"], ps["mx"] if ps["mx"] is not None else "*"), kind]
        if ps["dt"]: bits.append(ps["dt"].replace(S.XSD, "xsd:"))
        return " ".join(b for b in bits if b)
    c = ps.c
    mn = c["minCount"][0][1] if "minCount" in c else "0"; mx = c["maxCount"][0][1] if "maxCount" in c else "*"
    bits = ["%s..%s" % (mn, mx)]
    if "nodeKind" in c: bits.append(c["nodeKind"][0][1].replace(S.SH, ""))
    if "datatype" in c: bits.append(c["datatype"][0][1].replace(S.XSD, "xsd:"))
    if "in" in c: bits.append("one of %d listed values" % len(c["in"][0][1]))
    if "hasValue" in c: bits.append("must include %s" % c["hasValue"][0][1])
    if "node" in c: bits.append("nested " + c["node"][0][1].rsplit("/", 1)[-1].replace(":", ""))
    if "pattern" in c: bits.append("pattern")
    return " ".join(bits)


def is_mandatory(ps):
    if isinstance(ps, dict): return ps["mn"] >= 1
    return "minCount" in ps.c and int(ps.c["minCount"][0][1]) >= 1


def pretty_detail(group, detail):
    if group == "incomplete nested node":
        parts = []
        for tok in detail.split("; "):
            name, _, kind = tok.rpartition(":")
            parts.append("%s %s" % (name, kind))
        return "node: " + ", ".join(parts)
    return detail


# ------------------------------------------------------------------ data assembly
entries = D.load_entries()
E = {e["id"]: e for e in entries}
shape_rows = D.run_shapes(entries)
det_rows = D.detectors(entries)
N_CLASS = Counter(e["cls"] for e in entries)


def usage(cls, path):
    return sum(1 for e in entries if e["cls"] == cls and any(p == path for p, _ in e["by_s"].get(e["uri"], [])))


def pub_label(e, pred):
    out = []
    for p, o in e["by_s"].get(e["uri"], []):
        if p != pred: continue
        lab = None
        for pp, oo in e["by_s"].get(o["value"], []):
            if pp in ("http://xmlns.com/foaf/0.1/name", "http://www.w3.org/2006/vcard/ns#url", "http://www.w3.org/2006/vcard/ns#fn"): lab = oo["value"]; break
        out.append(lab or o["value"])
    return out


issues = OrderedDict()      # issue id -> dict
inst = []                   # (eid, issue id, detail)
hri_ids = {}; base_ids = {}
counter = {"H": 0, "B": 0}


def extra(key, e, group, detail):
    """Per-entry extra detail for mixed issues."""
    cls, req = key[1], key[2]
    has = lambda p: any(pp == p for pp, _ in e["by_s"].get(e["uri"], []))
    if req == "dcat:keyword": return "copy dct:keyword" if has(D.DCT + "keyword") else "no keywords anywhere: new content"
    if req == "dcat:accessURL": return "copy dcat:downloadURL" if has(D.DCAT + "downloadURL") else "no URL at all: new content"
    if req == "dcat:mediaType":
        v = [o["value"] for pp, o in e["by_s"].get(e["uri"], []) if pp == D.DCAT + "mediaType"]
        ok = all(re.match(r"^[a-z]+/[a-z0-9.+\-]+$", x) and x != "plain/text" for x in v)
        return "'%s' -> %s" % (", ".join(v), "IANA IRI (mechanical)" if ok else "not a media type: needs a human choice")
    if req == "dct:accessRights":
        for pp, o in e["by_s"].get(e["uri"], []):
            if pp == D.DCT + "accessRights":
                d = [x["value"] for q, x in e["by_s"].get(o["value"], []) if q == D.DCT + "description"]
                return ("statement: " + d[0][:60]) if d else "external IRI: " + o["value"][:50]
    if req == "dcat:theme" and cls == "DataService": return "no theme"
    return ""


for r in sorted(shape_rows, key=lambda r: (r["target"], CLASS_ORDER.index(r["cls"]) if r["cls"] in CLASS_ORDER else 9, r["req"], r["group"])):
    if r["target"] == "HealthRI":
        k = (r["cls"], r["req"], r["group"]); store = hri_ids; pre = "H"
    else:
        k = (r["cls"], r["req"], r["group"]); store = base_ids; pre = "B"
    if k not in store:
        counter[pre] += 1; iid = "%s%02d" % (pre, counter[pre]); store[k] = iid
        ps = r["ps"]
        if r["target"] == "HealthRI":
            auth = HRI.get(k)
            assert auth, "no authored text for %r" % (k,)
            req_txt, prac, fk, unit, note = auth
        else:
            req_txt = "Base: " + describe_ps(ps)
            n_use = usage(r["cls"], ps["path"] if isinstance(ps, dict) else ps.path)
            prac = "%d of %d %s entries publish this property at all" % (n_use, N_CLASS[r["cls"]], r["cls"])
            fk = {"missing": FK_REC, "invalid value": FK_MECH, "too many values": FK_MECH, "incomplete nested node": FK_ORG}[r["group"]]
            unit = "Per record"; note = "See Comparison-with-ERDERA-Base.md."
            if r["req"] in ("dpv:hasPersonalData", "dct:spatial") or r["req"].startswith("healthdcatap"): fk = FK_POL; note = "Base mandates a fixed value; HealthRI makes it optional (and uses another healthdcatap namespace). Probably not worth doing until the Base is revised."
            if r["req"] in ("dct:format", "dct:rights", "dcat:byteSize"): fk = FK_POL; note = "distribution.shacl does not parse; HealthRI does not require these. Probably not worth doing until the Base is revised."
            if r["req"] == "ejp:vpConnection": fk = FK_POL; note = "Base allows only VPDiscoverable, once; 15 records also publish VPContentDiscovery. Probably the Base should change."
            if r["req"] == "dcat:keyword": fk = FK_MIX
            if r["req"] in ("dct:identifier", "dct:modified", "dct:issued"): fk = FK_MECH
            if r["req"] == "dct:publisher" and r["group"] == "incomplete nested node": note = "Base wants name+description+landingPage (an Organisation), HealthRI wants identifier+homepage+mbox+name: different agent shapes."
        issues[iid] = dict(id=iid, target=r["target"], cls=r["cls"], req=r["req"], group=r["group"], required=req_txt, practice=prac, fixkind=fk,
                           unit=unit, note=note, mandatory=is_mandatory(ps), key=k)
    iid = store[k]
    d = pretty_detail(r["group"], r["detail"]); x = extra(("", r["cls"], r["req"]), E[r["eid"]], r["group"], r["detail"])
    inst.append((r["eid"], iid, (d + ("; " if d and x else "") + x).strip("; ")))
for r in det_rows:
    key = r["key"]; t, req_, prac, fk, unit, target, note = PRAC[key]
    if key not in issues:
        issues[key] = dict(id=key, target=target, cls="Various", req=t, group="", required=req_, practice=prac, fixkind=fk, unit=unit, note=note, mandatory=None, key=key)
    inst.append((r["eid"], key, r["detail"]))
# class for practice issues that are single-class
for key, cls in [("P-ROOT-DS", "FAIRDataPoint"), ("N-ROOT", "FAIRDataPoint"), ("N-REG", "PatientRegistry"), ("P-TYPO-FDP", "FAIRDataPoint"), ("P-ACCSVC-DS", "DataService"),
                 ("P-LOWER-DS", "DataService"), ("P-BLANKTITLE", "DataService"), ("P-NODIST", "Dataset"), ("P-VER-DS", "Dataset"), ("P-HOMEPAGE", "Catalog"), ("P-NOVP", "PatientRegistry")]:
    if key in issues: issues[key]["cls"] = cls
# distinct inputs (build-time counts)
for iid, iss in issues.items():
    eids = [e for e, i, _ in inst if i == iid]
    iss["eids"] = eids; iss["distinct"] = ""
    if iss["req"] == "dct:publisher" and iss["group"] == "incomplete nested node" and iss["target"] == "HealthRI":
        iss["distinct"] = len({l for e in eids for l in pub_label(E[e], D.DCT + "publisher")})
    if iss["req"] == "dcat:contactPoint" and iss["target"] == "HealthRI":
        iss["distinct"] = len({l for e in eids for l in pub_label(E[e], D.DCAT + "contactPoint")}) or ""
    if iss["req"] == "dcatap:applicableLegislation": iss["distinct"] = 1
    if iss["req"] == "dcat:mediaType" and iss["target"] == "HealthRI":
        iss["distinct"] = len({o["value"] for e in eids for p, o in E[e]["by_s"].get(E[e]["uri"], []) if p == D.DCAT + "mediaType"})
    if iss["req"] == "dct:accessRights" and iss["group"] == "invalid value" and iss["target"] == "HealthRI": iss["distinct"] = 2
    fam = Counter(E[e]["family"] for e in eids)
    iss["families"] = ", ".join("%s x%d" % (f, fam[f]) for f in FAMILIES if fam[f])
# order
def sort_key(iss):
    t = TARGET_ORDER.index(iss["target"]); c = CLASS_ORDER.index(iss["cls"]) if iss["cls"] in CLASS_ORDER else 9
    return (t, 0 if iss["cls"] != "Various" else 1, c, -len(iss["eids"]), iss["id"])
ordered = sorted(issues.values(), key=sort_key)
ISS_ROW0 = 5   # first data row on Gap_register

# ------------------------------------------------------------------ minimal xlsx writer
def col(n):
    s = ""
    while n: n, r = divmod(n - 1, 26); s = chr(65 + r) + s
    return s

class C:  # a cell
    def __init__(self, v=None, s=0, f=None): self.v, self.s, self.f = v, s, f

ST = dict(default=0, head=1, wrap=2, int=3, pct=4, title=5, bold=6, input=7, note=8, section=9, center=10, dec=11)

def cell_xml(ref, c):
    if not isinstance(c, C): c = C(c)
    s = ' s="%d"' % c.s if c.s else ""
    if c.f is not None:
        f = "<f>%s</f>" % escape(c.f)
        if isinstance(c.v, str): return '<c r="%s"%s t="str">%s<v>%s</v></c>' % (ref, s, f, escape(c.v))
        return '<c r="%s"%s>%s<v>%s</v></c>' % (ref, s, f, "" if c.v is None else repr(c.v) if isinstance(c.v, float) else c.v)
    if c.v is None or c.v == "": return '<c r="%s"%s/>' % (ref, s) if c.s else ""
    if isinstance(c.v, bool): return '<c r="%s"%s t="b"><v>%d</v></c>' % (ref, s, c.v)
    if isinstance(c.v, (int, float)): return '<c r="%s"%s><v>%s</v></c>' % (ref, s, c.v)
    txt = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(c.v))
    return '<c r="%s"%s t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>' % (ref, s, escape(txt))


def sheet_xml(rows, widths, freeze=None, autofilter=None, validations=None):
    out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">']
    out.append("<sheetViews><sheetView workbookViewId=\"0\">")
    if freeze:
        m = re.match(r"([A-Z]+)(\d+)", freeze); cx = 0
        for ch in m.group(1): cx = cx * 26 + ord(ch) - 64
        cx -= 1; ry = int(m.group(2)) - 1
        attrs = ""
        if cx: attrs += ' xSplit="%d"' % cx
        if ry: attrs += ' ySplit="%d"' % ry
        pane = "bottomRight" if cx and ry else ("bottomLeft" if ry else "topRight")
        out.append('<pane%s topLeftCell="%s" activePane="%s" state="frozen"/>' % (attrs, freeze, pane))
    out.append("</sheetView></sheetViews><sheetFormatPr defaultRowHeight=\"14\"/>")
    out.append("<cols>%s</cols>" % "".join('<col min="%d" max="%d" width="%s" customWidth="1"/>' % (i, i, w) for i, w in enumerate(widths, 1)))
    out.append("<sheetData>")
    for r, row in enumerate(rows, 1):
        cells = "".join(cell_xml("%s%d" % (col(i), r), c) for i, c in enumerate(row, 1))
        if cells: out.append('<row r="%d">%s</row>' % (r, cells))
    out.append("</sheetData>")
    if autofilter: out.append('<autoFilter ref="%s"/>' % autofilter)
    if validations:
        out.append('<dataValidations count="%d">' % len(validations))
        for rng, lst in validations:
            out.append('<dataValidation type="list" allowBlank="1" showErrorMessage="1" sqref="%s"><formula1>"%s"</formula1></dataValidation>' % (rng, escape(lst)))
        out.append("</dataValidations>")
    out.append("</worksheet>")
    return "".join(out)


STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<numFmts count="1"><numFmt numFmtId="164" formatCode="0.0%"/></numFmts>
<fonts count="6">
<font><sz val="10"/><name val="Arial"/></font>
<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Arial"/></font>
<font><b/><sz val="14"/><name val="Arial"/></font>
<font><b/><sz val="10"/><name val="Arial"/></font>
<font><i/><sz val="9"/><color rgb="FF595959"/><name val="Arial"/></font>
<font><sz val="10"/><color rgb="FF0000FF"/><name val="Arial"/></font>
</fonts>
<fills count="5"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FF1F3864"/><bgColor indexed="64"/></patternFill></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FFFFFF99"/><bgColor indexed="64"/></patternFill></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FFE7E6E6"/><bgColor indexed="64"/></patternFill></fill></fills>
<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border>
<border><left style="thin"><color rgb="FFBFBFBF"/></left><right style="thin"><color rgb="FFBFBFBF"/></right><top style="thin"><color rgb="FFBFBFBF"/></top><bottom style="thin"><color rgb="FFBFBFBF"/></bottom><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="12">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
<xf numFmtId="1" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="top"/></xf>
<xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="top"/></xf>
<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>
<xf numFmtId="0" fontId="3" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
<xf numFmtId="0" fontId="5" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
<xf numFmtId="0" fontId="4" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
<xf numFmtId="0" fontId="3" fillId="4" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="top" wrapText="1"/></xf>
<xf numFmtId="2" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="top"/></xf>
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""


def write_xlsx(path, sheets):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>%s</Types>' % "".join('<Override PartName="/xl/worksheets/sheet%d.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' % i for i in range(1, len(sheets) + 1)))
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>%s</sheets><calcPr calcId="191029" fullCalcOnLoad="1"/></workbook>' % "".join('<sheet name="%s" sheetId="%d" r:id="rId%d"/>' % (n, i, i) for i, (n, *_ ) in enumerate(sheets, 1)))
        z.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">%s<Relationship Id="rIdS" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>' % "".join('<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet%d.xml"/>' % (i, i) for i in range(1, len(sheets) + 1)))
        z.writestr("xl/styles.xml", STYLES)
        for i, (name, rows, widths, kw) in enumerate(sheets, 1):
            z.writestr("xl/worksheets/sheet%d.xml" % i, sheet_xml(rows, widths, **kw))


# ------------------------------------------------------------------ sheets
H = lambda *t: [C(x, ST["head"]) for x in t]
inst_by_issue = Counter(i for _, i, _ in inst)
n_entries = len(entries)
ENT0 = 5; ENT1 = ENT0 + n_entries - 1
EI_LAST = len(inst) + 1

# ---- Entry_issues
ei_rows = [H("Entry ID", "Issue ID", "Target", "Class", "Family", "Fix kind", "Detail")]
for eid, iid, det in sorted(inst, key=lambda x: (x[0], [i["id"] for i in ordered].index(x[1]))):
    iss = issues[iid]; e = E[eid]
    ei_rows.append([C(eid, ST["wrap"]), C(iid, ST["wrap"]), C(iss["target"], ST["wrap"]), C(e["cls"], ST["wrap"]), C(e["family"], ST["wrap"]), C(iss["fixkind"], ST["wrap"]), C(det, ST["wrap"])])
EI = "Entry_issues"
rng = lambda c: "%s!$%s$2:$%s$%d" % (EI, c, c, EI_LAST + 200)   # spare rows so appended issues are still counted

# ---- Gap_register
gr_rows = [[C("Gap register: every distinct problem, how many Lean-Index entries have it, and what kind of fix it needs", ST["title"])],
           [C("Entries affected = number of records to open and edit (counted by formula from the Entry_issues sheet; filter or annotate freely). Source snapshot 2026-11-30; see Readme for method and caveats.", ST["note"])],
           [],
           H("ID", "Target", "Class", "Issue (property or problem)", "Problem type", "Level", "Target requires / expects", "What the entries do today", "Entries affected", "Class size", "% of class", "Fix kind", "Suggested wave", "Edit unit", "Distinct inputs to supply (build-time count)", "Families affected", "Notes and decisions needed")]
for k, iss in enumerate(ordered):
    r = ISS_ROW0 + k; n = len(iss["eids"])
    if iss["target"] in ("HealthRI", "ERDERA Base"):
        lvl = "Mandatory" if iss["mandatory"] else "Optional (invalid when present)"
    else: lvl = "n/a"
    size = N_CLASS[iss["cls"]] if iss["cls"] != "Various" else n_entries
    f_size = 'IF(C%d="Various",COUNTA(Entries!$A$%d:$A$%d),COUNTIF(Entries!$D$%d:$D$%d,C%d))' % (r, ENT0, ENT1 + 200, ENT0, ENT1 + 200, r)
    gr_rows.append([C(iss["id"], ST["bold"] if False else ST["wrap"]), C(iss["target"], ST["wrap"]), C(iss["cls"], ST["wrap"]), C(iss["req"], ST["wrap"]), C(iss["group"], ST["wrap"]), C(lvl, ST["wrap"]),
                    C(iss["required"], ST["wrap"]), C(iss["practice"], ST["wrap"]),
                    C(n, ST["int"], 'COUNTIF(%s,A%d)' % (rng("B"), r)), C(size, ST["int"], f_size), C(n / size if size else 0, ST["pct"], 'IFERROR(I%d/J%d,0)' % (r, r)),
                    C(iss["fixkind"], ST["wrap"]), C(WAVE[iss["fixkind"]], ST["wrap"]), C(iss["unit"], ST["wrap"]), C(iss["distinct"], ST["int"]), C(iss["families"], ST["wrap"]), C(iss["note"], ST["wrap"])])
GR_LAST = ISS_ROW0 + len(ordered) - 1

# ---- Entries
cnt = defaultdict(Counter)
for eid, iid, _ in inst: cnt[eid][issues[iid]["target"]] += 1
en_rows = [[C("Entries: one row per healthy Lean-Index entry, with issue counts and a tracker for the manual edits", ST["title"])],
           [C("Yellow columns (Status, Owner, Notes) are for you. Counts are formulas over Entry_issues. 'Where to edit' = the FDP host the record lives on. HealthRI governs only Catalog, Dataset, Distribution and DataService.", ST["note"])],
           [],
           H("Entry ID", "Entry URI", "Title", "Class", "Index 'type' field", "Family", "Where to edit (host)", "HealthRI governs this class?", "HealthRI issues", "ERDERA Base issues", "Hygiene issues", "HealthRI issue IDs", "Status", "Owner", "Notes")]
for k, e in enumerate(entries):
    r = ENT0 + k
    ids = [iid for eid, iid, _ in inst if eid == e["id"] and issues[iid]["target"] == "HealthRI"]
    gov = "Yes" if e["cls"] in D.HRI_CLASSES else "No (no schema for this class)"
    cc = lambda t: 'COUNTIFS(%s,A%d,%s,"%s")' % (rng("A"), r, rng("C"), t)
    en_rows.append([C(e["id"], ST["wrap"]), C(e["uri"], ST["wrap"]), C(e["title"], ST["wrap"]), C(e["cls"], ST["wrap"]), C(e["index_type"], ST["wrap"]), C(e["family"], ST["wrap"]), C(e["host"], ST["wrap"]), C(gov, ST["wrap"]),
                    C(cnt[e["id"]]["HealthRI"], ST["int"], cc("HealthRI")), C(cnt[e["id"]]["ERDERA Base"], ST["int"], cc("ERDERA Base")),
                    C(cnt[e["id"]]["Practice (hygiene)"] + cnt[e["id"]]["HealthRI (no schema)"], ST["int"], '%s+%s' % (cc("Practice (hygiene)"), cc("HealthRI (no schema)"))),
                    C(", ".join(ids), ST["wrap"]), C("", ST["input"]), C("", ST["input"]), C("", ST["input"])])

# ---- Workload
wl = [[C("Workload: where the manual edits are", ST["title"])],
      [C("All numbers are formulas over Entries, Gap_register and Entry_issues. 'Issue instances' = fields to fix (an entry with 6 failing requirements counts 6); it is a count of edits, not a time estimate.", ST["note"])], []]
ER = lambda c: "Entries!$%s$%d:$%s$%d" % (c, ENT0, c, ENT1 + 200)
def sect(title): wl.append([C(title, ST["section"])] + [C("", ST["section"])] * 5)
nrow = lambda: len(wl) + 1
sect("1. HealthRI: by class")
wl.append(H("Class", "Entries", "Entries with at least one HealthRI issue", "HealthRI issue instances", "Average per entry", "Note"))
cls_rows = ["Catalog", "Dataset", "Distribution", "DataService"]
first = nrow()
for cname in cls_rows:
    r = nrow(); n = N_CLASS[cname]
    hits = sum(1 for e in entries if e["cls"] == cname and cnt[e["id"]]["HealthRI"] > 0); tot = sum(cnt[e["id"]]["HealthRI"] for e in entries if e["cls"] == cname)
    wl.append([C(cname, ST["wrap"]), C(n, ST["int"], 'COUNTIF(%s,A%d)' % (ER("D"), r)),
               C(hits, ST["int"], 'COUNTIFS(%s,A%d,%s,">0")' % (ER("D"), r, ER("I"))),
               C(tot, ST["int"], 'SUMIFS(%s,%s,A%d)' % (ER("I"), ER("D"), r)),
               C(tot / n, ST["dec"], 'IFERROR(D%d/B%d,0)' % (r, r)), C("", ST["wrap"])])
for cname in ["FAIRDataPoint", "PatientRegistry"]:
    r = nrow()
    wl.append([C(cname, ST["wrap"]), C(N_CLASS[cname], ST["int"], 'COUNTIF(%s,A%d)' % (ER("D"), r)), C("", ST["wrap"]), C("", ST["wrap"]), C("", ST["wrap"]), C("No HealthRI schema for this class", ST["wrap"])])
wl.append([C("Total (governed classes)", ST["bold"]), C(sum(N_CLASS[c] for c in cls_rows), ST["int"], "SUM(B%d:B%d)" % (first, first + 3)),
           C(sum(1 for e in entries if e["cls"] in cls_rows and cnt[e["id"]]["HealthRI"] > 0), ST["int"], "SUM(C%d:C%d)" % (first, first + 3)),
           C(sum(cnt[e["id"]]["HealthRI"] for e in entries if e["cls"] in cls_rows), ST["int"], "SUM(D%d:D%d)" % (first, first + 3)), C("", ST["wrap"]), C("", ST["wrap"])])
wl.append([])
sect("2. HealthRI: by kind of fix")
wl.append(H("Fix kind", "Suggested wave", "Distinct issues", "Entry edits (issue instances)", "Share of all HealthRI edits", ""))
f0 = nrow(); tot_ed = sum(len(i["eids"]) for i in issues.values() if i["target"] == "HealthRI"); fl = f0 + len(FIXKINDS) - 1
GRB = "Gap_register!$B$%d:$B$%d" % (ISS_ROW0, GR_LAST + 200); GRL = "Gap_register!$L$%d:$L$%d" % (ISS_ROW0, GR_LAST + 200)
for fk in FIXKINDS:
    r = nrow()
    di = sum(1 for i in issues.values() if i["target"] == "HealthRI" and i["fixkind"] == fk)
    ed = sum(len(i["eids"]) for i in issues.values() if i["target"] == "HealthRI" and i["fixkind"] == fk)
    wl.append([C(fk, ST["wrap"]), C(WAVE[fk], ST["wrap"]), C(di, ST["int"], 'COUNTIFS(%s,"HealthRI",%s,A%d)' % (GRB, GRL, r)),
               C(ed, ST["int"], 'COUNTIFS(%s,"HealthRI",%s,A%d)' % (rng("C"), rng("F"), r)),
               C(ed / tot_ed if tot_ed else 0, ST["pct"], 'IFERROR(D%d/D$%d,0)' % (r, fl + 1)), C("", ST["wrap"])])
wl.append([C("Total", ST["bold"]), C("", ST["wrap"]), C(sum(1 for i in issues.values() if i["target"] == "HealthRI"), ST["int"], "SUM(C%d:C%d)" % (f0, fl)),
           C(tot_ed, ST["int"], "SUM(D%d:D%d)" % (f0, fl)), C(1.0, ST["pct"], "SUM(E%d:E%d)" % (f0, fl)), C("", ST["wrap"])])
wl.append([])
sect("3. By family (= by FDP installation; manual edits are made on each host)")
wl.append(H("Family", "Entries", "HealthRI issue instances", "Average HealthRI issues per entry", "ERDERA Base issue instances", "Hygiene issue instances"))
for fam in FAMILIES:
    r = nrow(); ents = [e for e in entries if e["family"] == fam]
    h = sum(cnt[e["id"]]["HealthRI"] for e in ents); b = sum(cnt[e["id"]]["ERDERA Base"] for e in ents); hy = sum(cnt[e["id"]]["Practice (hygiene)"] + cnt[e["id"]]["HealthRI (no schema)"] for e in ents)
    wl.append([C(fam, ST["wrap"]), C(len(ents), ST["int"], 'COUNTIF(%s,A%d)' % (ER("F"), r)),
               C(h, ST["int"], 'SUMIFS(%s,%s,A%d)' % (ER("I"), ER("F"), r)), C(h / len(ents), ST["dec"], 'IFERROR(C%d/B%d,0)' % (r, r)),
               C(b, ST["int"], 'SUMIFS(%s,%s,A%d)' % (ER("J"), ER("F"), r)), C(hy, ST["int"], 'SUMIFS(%s,%s,A%d)' % (ER("K"), ER("F"), r))])
wl.append([])
sect("4. The 12 most widespread HealthRI issues (order fixed at build time; counts are live)")
wl.append(H("Issue ID", "Class", "Issue", "Entries affected", "Fix kind", ""))
top = sorted([i for i in issues.values() if i["target"] == "HealthRI"], key=lambda i: (-len(i["eids"]), i["id"]))[:12]
GRA = lambda c: "Gap_register!$%s$%d:$%s$%d" % (c, ISS_ROW0, c, GR_LAST + 200)
for iss in top:
    r = nrow(); m = 'MATCH(A%d,%s,0)' % (r, GRA("A"))
    wl.append([C(iss["id"], ST["wrap"]), C(iss["cls"], ST["wrap"], 'INDEX(%s,%s)' % (GRA("C"), m)),
               C(iss["req"] + (" (%s)" % iss["group"] if iss["group"] else ""), ST["wrap"]),
               C(len(iss["eids"]), ST["int"], 'INDEX(%s,%s)' % (GRA("I"), m)), C(iss["fixkind"], ST["wrap"], 'INDEX(%s,%s)' % (GRA("L"), m)), C("", ST["wrap"])])
wl.append([])
sect("5. Software, hygiene and 'no schema' issues (sorted by number of entries; counts are live)")
wl.append(H("Issue ID", "Class", "Issue", "Entries affected", "Fix kind", "Target"))
for iss in sorted([i for i in issues.values() if i["target"] in ("Practice (hygiene)", "HealthRI (no schema)")], key=lambda i: (-len(i["eids"]), i["id"])):
    r = nrow(); m = 'MATCH(A%d,%s,0)' % (r, GRA("A"))
    wl.append([C(iss["id"], ST["wrap"]), C(iss["cls"], ST["wrap"], 'INDEX(%s,%s)' % (GRA("C"), m)), C(iss["req"], ST["wrap"]),
               C(len(iss["eids"]), ST["int"], 'INDEX(%s,%s)' % (GRA("I"), m)), C(iss["fixkind"], ST["wrap"], 'INDEX(%s,%s)' % (GRA("L"), m)),
               C(iss["target"], ST["wrap"], 'INDEX(%s,%s)' % (GRA("B"), m))])
# ---- Readme
rd = [[C("FDP schema gap register: ERDERA Lean FDP Index vs HealthRI (migration target) and ERDERA Base", ST["title"])], [],
      [C("Purpose", ST["section"]), C("", ST["section"])],
      [C("What this is", ST["bold"]), C("A strategy aid for the HealthRI migration. It lists every distinct gap between the 116 healthy entries of the ERDERA Lean FDP Index and (1) the HealthRI FDP SHACL shapes, (2) the ERDERA Base shapes, and (3) data-hygiene problems found in the survey, with the number of entries (records to edit by hand) that exhibit each.", ST["wrap"])],
      [C("Snapshot", ST["bold"]), C("Index https://erdera-vp-index.linkeddata.systems/ on 2026-11-30: 122 entries, 116 healthy (status accepted, 0 failures, no warnings). HealthRI shapes: github.com/Health-RI/health-ri-metadata, branch develop, commit 18a18817a6ca6e356d94dc860c6f365f15630c4a (2026-11-20), Core/FairDataPointShape. ERDERA Base: the ERDERA Base folder of this repository.", ST["wrap"])],
      [], [C("Sheets", ST["section"]), C("", ST["section"])],
      [C("Gap_register", ST["bold"]), C("One row per distinct issue. Filter by Target, Class, Fix kind or Suggested wave. 'Entries affected' is a formula over Entry_issues.", ST["wrap"])],
      [C("Entries", ST["bold"]), C("One row per entry: class, family, host (where to edit), issue counts (formulas) and a tracker (Status, Owner, Notes: yellow cells).", ST["wrap"])],
      [C("Entry_issues", ST["bold"]), C("One row per (entry, issue): the long list behind every count. Generated; the Detail column says what exactly is wrong for that record.", ST["wrap"])],
      [C("Workload", ST["bold"]), C("Edits by class, by kind of fix, by family/host, and the most widespread issues.", ST["wrap"])],
      [], [C("Targets", ST["section"]), C("", ST["section"])],
      [C("HealthRI", ST["bold"]), C("Validation against the four class bundles that apply to our entries (Catalog, Dataset, Distribution, DataService). 0 of 107 entries conform. HealthRI defines no schema for an FDP root or a patient registry (see the 'HealthRI (no schema)' rows); nested Agent and Kind nodes are checked through sh:node whatever their rdf:type.", ST["wrap"])],
      [C("ERDERA Base", ST["bold"]), C("Validation against the ERDERA Base shapes (dcat:Resource shape applies to every entry). distribution.shacl does not parse, so its four Distribution constraints are hand-encoded.", ST["wrap"])],
      [C("Practice (hygiene)", ST["bold"]), C("Problems that neither schema requires fixing but that make migration harder (legacy namespaces, typos, leaked paths, test data...). Counted by dedicated detectors.", ST["wrap"])],
      [], [C("Fix kinds and waves", ST["section"]), C("", ST["section"])]]
for fk in FIXKINDS:
    desc = {FK_CFG: "Cause is the FDP software/installer: fix per installation, then edit the affected record.", FK_POL: "Someone must choose one answer; then it is applied everywhere.", FK_SCOPE: "No target schema exists; decide whether and how to map it.",
            FK_MECH: "The correct value is derivable from what the record already says (rename, retype, copy, append).", FK_HYG: "Existing data to delete or repair.", FK_MAP: "Needs a mapping rule and a human check.",
            FK_MIX: "Some records are mechanical, others need new content (the per-record Detail column says which).", FK_ORG: "Information about an organisation or person: define once (publisher, creator, contact) and link from many records.", FK_REC: "Information only the record owner has."}[fk]
    rd.append([C(fk, ST["bold"]), C("Wave: %s. %s" % (WAVE[fk], desc), ST["wrap"])])
rd += [[], [C("Caveats", ST["section"]), C("", ST["section"])],
       [C("Not pySHACL", ST["bold"]), C("pySHACL could not be installed. Shapes were parsed and applied with a small purpose-built engine (tools/shacl_lite.py) that supports exactly the constructs these files use and fails loudly on anything else; run against the ERDERA Base it reproduces 104 of 104 earlier hand-checked constraint counts. Re-run with pySHACL before quoting counts externally.", ST["wrap"])],
       [C("Index view", ST["bold"]), C("Counts describe what the Index harvested (it adds rdfs:isDefinedBy to every graph, which is ignored), not necessarily the raw FDP output. The EJPRD-wp13 host could not be compared against raw output (self-signed certificate).", ST["wrap"])],
       [C("Counts", ST["bold"]), C("'Entries affected' counts records. Several issues hit the same record (a Dataset typically has 6 HealthRI issues), so total edits are larger than the number of records. Mandatory vs optional is the shape's minCount; optional properties only fail when present and invalid.", ST["wrap"])],
       [C("Waves", ST["bold"]), C("'Suggested wave' is my grouping by kind of effort, not a project plan.", ST["wrap"])],
       [], [C("Tracker legend and example", ST["section"]), C("", ST["section"])],
       [C("Yellow cells", ST["bold"]), C("Status, Owner and Notes on the Entries sheet are for you to fill in. Status has a drop-down: To do / In progress / Done / Won't fix.", ST["wrap"])],
       [C("Example row", ST["bold"]), C("Status: In progress   |   Owner: A. Curator   |   Notes: publisher record created; waiting for the contact e-mail", ST["wrap"])],
       [C("Regenerating", ST["bold"]), C("python3 -I tools/build_workbook.py   (inside 'ERDERA in practice'; needs data/index-snapshot.json.gz from tools/survey.py)", ST["wrap"])]]

sheets = [
    ("Readme", rd, [24, 130], {}),
    ("Gap_register", gr_rows, [8, 14, 13, 30, 16, 14, 46, 46, 10, 9, 9, 30, 18, 24, 14, 34, 60], dict(freeze="E5", autofilter="A4:Q%d" % GR_LAST)),
    ("Entries", en_rows, [8, 46, 34, 13, 13, 13, 30, 16, 10, 10, 10, 26, 13, 16, 40], dict(freeze="D5", autofilter="A4:O%d" % ENT1, validations=[("M%d:M%d" % (ENT0, ENT1 + 100), "To do,In progress,Done,Won't fix")])),
    ("Entry_issues", ei_rows, [9, 10, 18, 14, 14, 36, 70], dict(freeze="A2", autofilter="A1:G%d" % EI_LAST)),
    ("Workload", wl, [40, 26, 46, 26, 40, 24], {}),
]
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
write_xlsx(OUT, sheets)
print("wrote", OUT, "| issues:", len(ordered), "| entry-issue rows:", len(inst), "| entries:", n_entries)
print("by target:", Counter(i["target"] for i in ordered))
