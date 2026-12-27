# Sextans Fix Installation

Sextans Fix is the FAIR data record component of the Sextans Suite.  It can be run independently of Sextans Sight, and is intended to be deployed on a separate network segment with appropriate security for handling (anonymized) clinical records.

It consists of 4 "dockreized" components, all of them _mandatory_, but with different requirements for activation.

- Virtuoso - holds the RDF-formatted record data
- Transformation Daemon - this is the orchestrator for the RDF transformation
- Yarrrml-rdfizer - this executes the CSV to RDF transformation using the CARE-SM models
- CARE-SM - this does enrichment and quality control over the CSV data prior to transformation



## CONTENTS

- [Installation requirements](#requirements)
- [Downloading Fix](#downloading)
- [Installing Fix](#installing)
- [Letting Severance Internal query this Virtuoso](#severance)
- [Quick Start - Data Transformations](#testing)

<a name="requirements"></a>

## Requirements

To use Sextans Fix you `must` meet the following requirements.

**User requirements (Person who is deploying this solution)**

- Basic knowledge about Docker​
- Basic GitHub knowledge​

**System requirements​ (Machine where this solution is being deployed)**

- Docker engine ​
- Docker-compose application​

---

<a name="downloading"></a>

## Downloading

#### Sextans Fix

To get Sextans Fix clone this repository to your machine.

```sh
git clone https://github.com/wilkinsonlab/Sextans-Suite.git
```

---



## Installing

<a name="installing"></a>

## Preparing for Installation

At the beginning of the installation process you are asked three questions:

### A Prefix for your installation
The prefix is used as a "namespace" to isolate indepdent Fix installations from one another.  This allows you to run multiple CARE-SM Data servers on the same machine.  The prefix is used for the docker network, docker volumes, and appears in the configuration files and docker-compose yaml files.  This can be any set of letter/number characters.  Please do not use punctuation characters.  e.g. 'euronmd1'  We will use *'ACME'* for the remainder of this document.

### Port for the transformation daemon
This is the port that will listen for requests to trigger a data transformation. It responds only to an "empty" HTTP GET request, does not allow any parameters, and does not process the HTTP request in any way. It is bound to `127.0.0.1`, so it can only be reached from the server itself. You open it in a web browser, so the installer refuses ports that browsers block; a port in the range ~4000-10000, such as 4567, is a safe choice.

Earlier versions of the installer also asked for a Virtuoso port. Virtuoso no longer has a port on the host at all; see [Securing your Sextans Fix server](#securing-your-sextans-fix-server).

### Virtuoso dba password
Virtuoso ships with no password set for its `dba` superuser until one is configured. The
installer asks you to choose a password (minimum 12 characters) and configures Virtuoso with it
automatically during installation, via the container's own `DBA_PASSWORD` startup setting. Keep
this password somewhere safe; it is also written (file mode 600) into the generated `.env` file
in your production server folder.


## Installing Sextans Fix

Once you have completed the "Downloading" section of this tutorial, and you have prepared your answers to the questions, cd into the `/Fix-install/` folder and run the instaler.

```
bash ./install-sextans-fix.sh
```

This script will bootstrap Virtuoso, secured with the password you chose. Virtuoso is a single database per instance -- isolation between different prefix installs sharing a host comes from each install running its own Virtuoso container and volume, not from graph naming. Your record data is written into the named graphs specified by the CARE-SM transformation output itself (one graph per patient record, e.g. *http://my.domain.org/data/&lt;id&gt;_Record*), not into a single graph named after your prefix. The one exception is any triples that a mapping produces without a named graph: these go into your install's own graph, `urn:ACME-sextans-fix` (the `TRIPLESTORE_GRAPH` in your `.env`), which is replaced on every transformation.

### If you abort installation before it completes...

This can (and probably will) leave you in a state that needs some careful attention.  In particular, find any Virtuoso Docker Volumes *_that have your PREFIX_* and remove them `docker volume rm ACME-virtuoso`.  If it will not delete, it will be due to the existence of a docker container that uses it.  You can safely delete this docker container also.  `docker rm AJDIRDjdsfhwe83hewfewkw5`.  Again, make sure you are deleting the right things!


### The folder with your final server configuration

The installer will create a sub-folder `ACME-Sextans-Fix` underneath the folder where you ran your installation. This folder contains all of your server configuration files.  You can copy this folder anywhere on your system, e.g. to keep your servers all in one folder outside of your GitHub copy.  Inside that folder is a customized docker-compose file (docker-compose-ACME.yml) for your deployment.  So for example, you would issue the commands:

```

cp -r ACME-Sextans-Fix ~/SERVERS/
cd ~/SERVERS/ACME-Sextans-Fix
docker-compose -f docker-compose-ACME.yml up

```

Your Fix server is now running. Its only port on the host is the transformation trigger port you chose.

## Securing your Sextans Fix server

In principle, none of these components will have any internet-facing interfaces; nevertheless
Virtuoso is secured as part of installation.

Every image we ship is scanned for known vulnerabilities, and the full, unfiltered results are
published -- see [Security & vulnerability transparency](../Security/VULNERABILITY_TRIAGE.md) for
how to look up what applies to the image tag you're running, and how to read our disposition on
each open finding before you decide to deploy or update.

#### Virtuoso

Virtuoso has **no port on the host**. The other containers reach it over the install's own Docker
network, and nothing in the pipeline needs it to be reachable from outside. That network is also
*internal*: Virtuoso, the CARE-SM Toolkit and the YARRRML transformer cannot reach the internet at
all, so even if one of them were compromised it could not send your data anywhere. Only
`cde-box-daemon` has internet access, which it needs to fetch the latest CARE-SM-2 mapping. You can still query it
from the server itself: see [Checking and querying your data](#checking-and-querying-your-data)
below. (Earlier versions published it on `127.0.0.1` only so that these checks could be done in a
browser, which was not worth an open port onto patient-level data.)

The installer already does the following for you automatically, using the password you provided
at the "Virtuoso dba password" prompt:

1.  Set the `dba` superuser's password -- done automatically during installation, via Virtuoso's
    own `DBA_PASSWORD` startup setting. Your chosen password is stored (file mode 600) in the
    generated `.env` file. There's no separate "turn security on" step -- write
    access to Virtuoso's SPARQL Update endpoint always requires this password.
2.  Lock down anonymous reads. Virtuoso's unauthenticated `/sparql` endpoint can, by default, read
    every graph in the store. The installer runs a one-time SQL script
    (`virtuoso-initdb/lockdown-anonymous-sparql.sql`) when it first creates the database that
    removes this default, so all data access -- read or write -- now requires the same
    Digest-authenticated `dba` credentials.

Record data is written into per-record named graphs produced by the CARE-SM transformation
itself, in a single Virtuoso database per install.


### Checking and querying your data

To check that a transformation loaded, run a SPARQL query as `dba` with Virtuoso's own `isql`
tool, inside the Virtuoso container. From your `ACME-Sextans-Fix` folder, this counts the triples
in each record graph:

```
docker compose -f docker-compose-ACME.yml exec virtuoso isql 1111 dba "<your dba password>" \
  'EXEC=SPARQL SELECT ?g (COUNT(*) AS ?triples) WHERE { GRAPH ?g { ?s ?p ?o } FILTER(STRSTARTS(STR(?g), "http://my.domain.org/data/")) } GROUP BY ?g LIMIT 20;'
```

and this counts the records loaded:

```
docker compose -f docker-compose-ACME.yml exec virtuoso isql 1111 dba "<your dba password>" \
  'EXEC=SPARQL SELECT (COUNT(DISTINCT ?g) AS ?records) WHERE { GRAPH ?g { ?s ?p ?o } FILTER(STRSTARTS(STR(?g), "http://my.domain.org/data/")) };'
```

Replace `http://my.domain.org/data/` with the `baseURI` in your `.env` (your record graphs all live
under it), and `<your dba password>` with `TRIPLESTORE_PASS` from `.env`. Any query must start with
`SPARQL` and end with a semicolon. With the older standalone binary, write `docker-compose` instead
of `docker compose`.

Two things to know:

*   **The password is on the command line**, so other users of this server can see it in the
    process list while the command runs. Run it on a server where only administrators have
    accounts, which is how Fix is meant to be deployed anyway.
*   **Query as `dba`, as above.** Virtuoso's unauthenticated SPARQL endpoint returns no rows, even
    though your data is there, because the installer removed anonymous read access to every graph
    (see above). An empty result there does not mean the load failed. **Please don't "fix" this by
    giving the anonymous user read access back** (`DB.DBA.RDF_DEFAULT_USER_PERMS_SET('nobody', 1)`
    or similar): that would make every record readable by anything that can reach Virtuoso, which
    for patient-level data is exactly the exposure the lockdown exists to prevent.

### Delete processed data files once they're safely loaded

`Sextans-Fix/data` is bind-mounted into `cde-box-daemon` and `yarrrml-rdfizer`, both of which run
as fixed-UID non-root users that generally won't match your host user -- so the install script
opens this folder to any local user (`chmod -R o+rwX`) so those containers can read and write it.
That means your source CSV and the generated RDF in `data/triples/` sit on disk, readable by any
local user on the host, for as long as you leave them there. Once you've confirmed a transformation
loaded successfully into Virtuoso, delete the CSV and `data/triples/*.nq` files rather than leaving
them in place -- they're not needed after a successful load, since the data of record from that
point on is what's in Virtuoso.

The installer also sets a default ACL on `data/` (if your system has the `acl` package) so any
file or folder you add here *later* -- a new CSV, a fresh `data/custom/` folder -- automatically
gets the same permissions, without you needing to re-run chmod every time. If `setfacl` isn't
available on your server, the installer prints a warning and you'll need to run
`chmod -R o+rwX ./data` by hand (from inside `Sextans-Fix/`) after adding new source files, before
triggering a transformation -- otherwise the transformation can fail with a file-not-found error
on the new file, since the containers (running as their own fixed UID) can't see into a folder
their user has no read/execute permission on yet.


<a name="severance"></a>

### Letting Severance Internal query this Virtuoso

[Severance](https://github.com/FAIR-Data-Systems/Severance) lets outside callers run only the queries
you have approved. Its **Internal** component is the part that queries this Virtuoso. Out of the box it
cannot: Virtuoso has no port, its network is internal, and only `dba` can read. **Do NOT give Severance
the `dba` account, and do NOT publish Virtuoso's port to make this work!** Instead, with Severance
Internal on this same server:

**1. Create the network Internal and Virtuoso will share** (once per server; skip it if it exists):

    docker network create --internal severance-triplestore

**2. Put Virtuoso on it**, under the name `triplestore`. In your `docker-compose-ACME.yml`:

```diff
   virtuoso:
     ...
     networks:
-      - ACME-backend
+      ACME-backend: {}
+      severance-triplestore:
+        aliases: [triplestore]
 ...
 networks:
   ACME-backend:
     internal: true
   ACME-egress:
+  severance-triplestore:
+    external: true
```

(If you run more than one install on this server, give each Virtuoso its own name, e.g.
`acme-triplestore`.) **Rerunning the installer overwrites this file**, so redo this change after a
reinstall.

**3. Create a read-only account for Severance.** From your `ACME-Sextans-Fix` folder, as `dba`:

    docker compose -f docker-compose-ACME.yml exec -T virtuoso isql 1111 dba "<your dba password>" <<'EOF'
    DB.DBA.USER_CREATE('severance', '<a new password for Severance>');
    GRANT SPARQL_SELECT TO "severance";
    DB.DBA.RDF_DEFAULT_USER_PERMS_SET('severance', 1);
    EOF

These create the account, let it use the SPARQL endpoints, and let it read every graph -- it can read
all your records, so guard its password like `dba`'s. It cannot write: an `INSERT` with it is refused
(`SR186: No permission`). What outside callers can get is still limited to the queries you install in
Severance Internal.

**4. Restart Virtuoso:** `docker compose -f docker-compose-ACME.yml up -d`.

**5. In Severance Internal's `.env`:**

    TRIPLESTORE_URL=http://triplestore:8890/sparql-auth
    TRIPLESTORE_USER=severance
    TRIPLESTORE_PASS=<the password from step 3>

and add Internal to the `severance-triplestore` network, in Internal's `docker-compose.yml`. Which
change depends on where Severance External runs:

- **External on another server** (the usual Severance setup): Internal joins `severance-triplestore`
  AND keeps its `default` network. **Don't leave out `default`!** `severance-triplestore` has no route
  out, so Internal could no longer reach External.

  ```diff
       user: "${UID:-1000}:${GID:-1000}"
  +    networks:
  +      default: {}
  +      severance-triplestore: {}
  +
  +networks:
  +  severance-triplestore:
  +    external: true
  ```

  `EXTERNAL_URL` stays External's real address. See also
  [Installing Internal](https://github.com/FAIR-Data-Systems/Severance/blob/master/internal/README.md).
- **External on this same server:** follow Severance's guide
  [Running everything on one server](https://github.com/FAIR-Data-Systems/Severance/blob/master/docs/ONE_SERVER.md) instead -- Internal then joins a shared `severance`
  network at a fixed address, and External needs no published port.

**Check:** `docker network inspect severance-triplestore --format '{{range .Containers}}{{.Name}} {{end}}'`
should list this Virtuoso and Severance Internal -- **nothing else.** Never put Virtuoso on the network
Severance External or a facade uses: they face the internet.

This was tested on 2026-12-27 with this installer's Virtuoso image and anonymous-read lockdown: the
`severance` account could read, its writes and Basic authentication were refused, and a container
outside `severance-triplestore` could not even resolve Virtuoso's name.


# CARE-SM Sextans Fix Quick Start!
<a name="testing"></a>
---

**Sextans Fix** is fully compatible with the **Clinical And Registry Entries Semantic Model (CARE-SM)**. This software implements a workflow that uses **CSV** and **YARRRML** templates to define the RDF shape and perform the transformation.

The only requirement is a **CSV template** that contains patient data based on CARE-SM. Once you have created and populated your CSV template(s), place the file(s) into the `Sextans-Fix/data` folder. 

---

## How to Populate the CSV?

An example CSV data file called **`Diagnosis.csv`** is included in `Sextans-Fix/data`. This file can be used as a default test option if you are unsure how to prepare your own template.  

If you want to use your own data, remove the `Diagnosis.csv` file and follow one of the options below:

1. **Map your own data:**  
   Check the [CARE-SM-2 Glossary documentation](https://care-sm-semantic-model-v2.readthedocs.io/en/latest/), which contains all the details needed for creating and populating your CSV template. If you're coming from the original CARE-SM's CSV schema, see the [Migrating from CARE-SM v1](https://care-sm-semantic-model-v2.readthedocs.io/en/latest/migration.html) page first -- several columns were renamed or restructured (e.g. Diagnosis's old `valueIRI` column is now `target`/`value`/`value_datatype`, with real boolean support).

2. **Use predefined synthetic data:**  
   CARE-SM-2 provides a set of synthetic CSV data tables for testing FiaB. You can find them [here](https://github.com/wilkinsonlab/CARE-Semantic-Model-Version-2/tree/main/implementation/CSV/).

> **Note:** CSV filenames are **not flexible**. They are controlled by a specific vocabulary described in the [CARE-SM-2 Glossary documentation](https://care-sm-semantic-model-v2.readthedocs.io/en/latest/).  

### Using your own datatype (not part of CARE-SM-2)

If you have data that doesn't fit any CARE-SM-2 model, you can bring your own CSV and your own
YARRRML mapping for it, entirely independent of the CARE-SM-2 pipeline above. Drop both into
`Sextans-Fix/data/custom/`, using matching basenames: `custom/<name>.csv` and
`custom/<name>_yarrrml.yaml`. Your mapping's own `source: access:` must point at the absolute
in-container path `/mnt/data/custom/<name>.csv`. Every transformation trigger picks up every
matching pair it finds there automatically -- no configuration needed beyond the two files
existing with matching names. A CSV with no matching mapping (or vice versa) is skipped with a
warning in the logs, not treated as an error; it won't block the CARE-SM-2 transformation.

Custom data lands in Virtuoso exactly like CARE-SM-2 data does. One thing to be aware of: each
transformation replaces the *previous* transformation's data (see below), but only in graphs under
your configured `baseURI`, plus your install's own graph for triples without a named graph. If you
want your custom data to be replaced on each run too, mint its graphs under `baseURI`, or leave
its triples without a graph. Data in graphs anywhere else is never removed, so it accumulates
across runs.

---

## Running the Transformation

Once your CSV data table is located in `Sextans-Fix/data`, you can trigger the transformation by opening `http://localhost:4567/` in a web browser on the server itself (use the trigger port you chose during installation, if it is not 4567). 

Before doing anything else, the trigger pulls the latest CARE-SM-2 model/mapping from its
upstream repository, so every transformation always uses the current CARE-SM-2 release -- you
never need to manually update anything to get model improvements. That auto-pulled mapping is
smoke-tested against a small known-good fixture before it's trusted: if a fresh pull ever fails
that check (a broken or tampered upstream), the previous, already-verified mapping keeps being
used instead, and a warning is logged -- your transformation still runs, just against the last
mapping known to work.

After a few seconds, your output RDF data will appear under `Sextans-Fix/data/CARE/triples/`
(plus `data/custom-<name>/triples/` for each custom datatype, if any) and will also be
automatically uploaded into Virtuoso, into the per-record named graphs generated by the CARE-SM
transformation. Each run **replaces** the previous run's data rather than accumulating alongside it.
The previous run's graphs (those under your configured `baseURI`) are removed only once the new data
is fully loaded. If loading fails, the page shows an error, and the previous data stays as it was.

A large table can take a while to transform, and the browser tab will sit there waiting until it
finishes. **Do not reload the page or open it in a second tab to "retry" while a run is in
progress** -- let the first run finish. Only one transformation runs at a time: if you trigger
another while one is still running, the server simply replies `A transformation is already
running` and leaves the in-progress run untouched.
