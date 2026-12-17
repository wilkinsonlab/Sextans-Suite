# Sextans Sight Installation

Sextans Sight is the Metadata service of the Sextans Suite.  

It consists of 4 "dockreized" components, all of them _mandatory_ and all of them _must be running at all times._

- FDP Client - Provides the Web front-end
- FDP Server - Provides the metadata access and talks to front-end
- MongoDB - holds database schema and user authentication information
- Virtuoso - holds the RDF metadata for the overall service


## CONTENTS

- [Installation requirements](#requirements)
- [Downloading Sight](#downloading)
- [Installing Sight](#installing)
- [Configuring for ERDERA](#configuring)
- [Securing your Server](#securing)
- [Branding and Personalizing](#branding)
- [Onboarding to the ERDERA Virtual Portal](#onboarding)

<a name="requirements"></a>

## Requirements

To use Sextans Sight you `must` meet the following requirements.

**User requirements (Person who is deploying this solution)**

- Basic knowledge about Docker​
- Basic GitHub knowledge​

**System requirements​ (Machine where this solution is being deployed)**

- Docker engine ​
- Docker-compose application​
- Accessible via HTTP(S) calls from your user community (local or global)

---

<a name="downloading"></a>

## Downloading

#### Sextans Sight

To get Sextans Sight clone this repository to your machine.

```sh
git clone https://github.com/wilkinsonlab/Sextans-Suite.git
```

---



## Installing


<a name="installing"></a>

## Preparing for Installation

At the beginning of the installation process you are asked four questions:

### A Prefix for your installation
The prefix is used as a "namespace" to isolate indepdent Sight installations from one another.  This allows you to run multiple Metadata servers on the same machine.  The prefix is used for the docker network, docker volumes, and appears in the configuration files and docker-compose yaml files.  This can be any set of letter/number characters.  Please do not use punctuation characters.  e.g. 'euronmd1'  We will use *'ACME'* for the remainder of this document.

### Your permanent GUID
For production installations, you should have already decided what your server URL will be, you should have already set up a Permanent Identifier redirect (e.g. using w3id), and you should already have a reverse proxy on your server to manage incoming requests from that redirect and point them at a specific localhost:PORT.  

For test installations, you can use a localhost:PORT address here.  Everything will work, but you cannot register your server in the central metadata index (e.g. the ERDERA VP Index). In this case, your PORT must match your answer to the next question about Sight Server port.

### Port for your Sight Server
This is the port that will be used by the FDP Client component.  This is validated against a list of "banned" ports (ports that are likely to be used by other software on your system).  It is a good idea to stay in the range of ~4000-10000.  If you have already set up an SSL proxy, this is the port that your proxy will point to.

Earlier versions of the installer also asked for a Virtuoso port. Virtuoso no longer has a port on the host at all; see [Securing your Sextans Sight server](#securing-your-sextans-sight-server).

### Virtuoso dba password
Virtuoso ships with no password set for its `dba` superuser until one is configured. The
installer asks you to choose a password (minimum 12 characters) and configures Virtuoso with it
automatically during installation, via the container's own `DBA_PASSWORD` startup setting. Keep
this password somewhere safe; it is also written into the generated `application-ACME.yml` file
(mode 644 -- the `fdp` container needs to read it as its own user, not yours) and `.env` file
(mode 600) in your production server folder.

### MongoDB root password
You are not asked for this one -- a random password is generated automatically during
installation (same convention as the FDP server's JWT signing secret) and configures MongoDB's
root user via the container's own `MONGO_INITDB_ROOT_USERNAME`/`_PASSWORD` startup settings. As
with the Virtuoso password above, this is written into `application-ACME.yml` (mode 644) and
`.env` (mode 600); there is nothing you need to do to enable it.


## Installing Sextans Sight

Once you have completed the "Downloading" section of this tutorial, and you have prepared your answers to the questions, cd into the `/Sight-install/` folder and run the instaler.

```
bash ./install-sextans-sight.sh
```

This script will bootstrap your FAIR Data Point and its associated Virtuoso instance, secured with the password you chose. Your metadata is stored in Virtuoso's single database.

### If you abort installation before it completes...

This can (and probably will) leave you in a state that needs some careful attention.  In particular, find any Virtuoso Docker Volumes *_that have your PREFIX_* and remove them `docker volume rm ACME-virtuoso`.  If it will not delete, it will be due to the existence of a docker container that uses it.  You can safely delete this docker container also.  `docker rm AJDIRDjdsfhwe83hewfewkw5`.  Again, make sure you are deleting the right things!


### The folder with your final server configuration

The installer will create a sub-folder `ACME-Sextans-Sight` underneath the folder where you ran your installation. This folder contains all of your server configuration files.  You can copy this folder anywhere on your system, e.g. to keep your servers all in one folder outside of your GitHub copy.  Inside that folder is a customized docker-compose file (docker-compose-ACME.yml) for your deployment.  So for example, you would issue the commands:

```

cp -r ACME-Sextans-Sight ~/SERVERS/
cd ~/SERVERS/ACME-Sextans-Sight
docker-compose -f docker-compose-ACME.yml up

```

Your Sight server is now running at the Sight Server port you selected; that is its only port on the host.

<a name="configuring"></a>

## Configuring for ERDERA

There is a docker image that will auto-configure your Sight server to be compliant with ERDERA metadata expectations.

    1. with the Sight server still running....
    2. cd into `FDP_Configs/ERDERA_Base/`
    3. run the configuration script:

```
./run-erdera-configuration.sh
```

It will ask you for the port you chose for the FDP during installation, then build and run the configuration container for you — no manual `docker` commands needed. (If you'd rather skip the prompt, set `FDP_PORT` in your shell first, e.g. `FDP_PORT=8000 ./run-erdera-configuration.sh`.)

You will see a lot of information flowing on the screen.  You can probably ignore it unless there is a crash.

__Nota Bene: This script can only be run one time!__  Please do not run it again unless you really know what you're doing.

## Configuring for Health-RI (instead of ERDERA)

To use the [Health-RI Core metadata schema](https://github.com/Health-RI/health-ri-metadata) v2.1.0
instead, do the same from `FDP_Configs/HealthRI/`:

```
./run-healthri-configuration.sh
```

Run one configuration or the other, not both, and run it before anyone creates metadata: records
made under the old schemas are not converted. The Health-RI script can safely be run again.

Both scripts also stop the FDP describing itself as a `dcat:DataService`. Out of the box, the FDP
types its own root record as a DCAT Data Service, which confuses harvesters and the Virtual
Platform; after either script it is typed only as a FAIR Data Point (`fdp-o:FAIRDataPoint`,
`fdp-o:MetadataService`).

<a name="securing"></a>

## Securing your Sextans Sight server

There are two components that you need to be aware of:  Virtuoso and the FAIR Data Point Client.

Every image we ship is scanned for known vulnerabilities, and the full, unfiltered results are
published -- see [Security & vulnerability transparency](../Security/VULNERABILITY_TRIAGE.md) for
how to look up what applies to the image tag you're running, and how to read our disposition on
each open finding before you decide to deploy or update.

#### Virtuoso

Virtuoso has **no port on the host**. The FAIR Data Point reaches it over the install's own Docker
network, and nothing in Sight needs it to be reachable from outside; the FDP's own REST API is the
public interface to your metadata. That network is also *internal*: Virtuoso and MongoDB cannot
reach the internet at all. The FAIR Data Point server and its web client are also on an ordinary
network: the server needs internet access to register with an index, and the web client serves your
Sight Server port. The web client can reach only the FDP server, never Virtuoso or MongoDB
directly. You can still query Virtuoso from the server itself: see
[Checking and querying your data](#checking-and-querying-your-data) below. (Earlier versions
published it on `127.0.0.1` only so that these checks could be done in a browser.)

The installer already does the following for you automatically, using the password you provided
at the "Virtuoso dba password" prompt:

1.  Set the `dba` superuser's password -- done automatically during installation, via Virtuoso's
    own `DBA_PASSWORD` startup setting. Your chosen password is stored in `application-ACME.yml`
    (mode 644, see above) and `.env` (mode 600), alongside a freshly-generated JWT signing secret
    for the FDP server. There's no separate "turn security on" step -- write access to Virtuoso's SPARQL
    Update endpoint always requires this password.
2.  Lock down anonymous reads -- by default, Virtuoso's unauthenticated `/sparql` endpoint can
    read every graph in the store. The installer runs a one-time SQL script
    (`virtuoso-initdb/lockdown-anonymous-sparql.sql`) when it first creates the database that
    removes this default. FDP's own REST API remains the intended public-read interface for your
    metadata, with its own access model -- this only closes the raw triple-store's direct SPARQL
    endpoint as a separate, unnecessary attack surface.



#### Checking and querying your data

To look at what is in the triple store, run a SPARQL query as `dba` with Virtuoso's own `isql`
tool, inside the Virtuoso container. From your `ACME-Sextans-Sight` folder, this lists the types of
resource stored (Virtuoso's own system types filtered out):

```
docker compose -f docker-compose-ACME.yml exec virtuoso isql 1111 dba "<your dba password>" \
  'EXEC=SPARQL SELECT DISTINCT ?t WHERE { ?s a ?t FILTER(!STRSTARTS(STR(?t), "http://www.openlinksw.com")) } LIMIT 50;'
```

Replace `<your dba password>` with `TRIPLESTORE_PASS` from `.env`. Any query must start with
`SPARQL` and end with a semicolon. With the older standalone binary, write `docker-compose` instead
of `docker compose`.

Two things to know:

*   **The password is on the command line**, so other users of this server can see it in the
    process list while the command runs. Run it on a server where only administrators have
    accounts.
*   **Query as `dba`, as above.** Virtuoso's unauthenticated SPARQL endpoint returns no rows, even
    though your metadata is there, because the installer removed anonymous read access to every
    graph (see above). **Please don't "fix" this by giving the anonymous user read access back**
    (`DB.DBA.RDF_DEFAULT_USER_PERMS_SET('nobody', 1)` or similar): the FDP's own REST API is the
    intended public-read interface, and the raw triple store should not be a second one.

#### FAIR Data Point Client

| Service name    | Local deployment                               | Production deployment |
| --------------- | ---------------------------------------------- | --------------------- |
| FAIR Data Point | [http://localhost:7070](http://localhost:7070) | https://perma-url.org/path |


The default FAIR Data Point Client Administrator credentials are:

| Username                      | Password   |
| ----------------------------- | ---------- |
| `albert.einstein@example.com` | `password` |

1.  Create a new Administrator account (if you don't do this immediately, you will be permanently locked-out and will need to start again!)
2.  Remove the default Administrator and USER accounts
3.  You will need to login again as the new administrator (step 1)
4.  If you want to create a USER type account, go ahead, but this is optional
5.  Login to the FDP and begin adding metadata

Note that you need the Administrator credentials to login to the FAIR Data Point API and get a token to do any API-based operation.

<a name="branding"></a>

## Branding your Sight server

#### Update the colors and logo

- go to the `ACME-Sextans-Sight/fdp` folder
- add your preferred logo file into the ./assets subfolder
- edit the ./variables.scss to point to that new logo file, and select its display size (or keep the default)
- to change the default colors, edit the first two lines to select the primary and secondary colors (the horizontal bar on the default http://localhost:7070 homepage shows the primary color on the left and the secondary color on the right)
- if you have a preferred favicon, replace the one in that folder with your preferred one.
- now go back to the ACME-Sextans-Sight folder and bring the docker-compose back up. Your FDP client will now be customized with your preferred icons and colors

<a name="onboarding"></a>

#### Register with the ERDERA Virtual Portal central index

To register yourself with the central index of FAIR Data Points (e.g. the ERDERA FDP Index) you need to edit one file

```
~/SERVERS/ACME-Sextans-Sight/fdp/application.yml

```

The line you need to edit is:

```
    clientUrl: http://localhost:7070

```

Replace the `http://localhost:7070` URL with your own production URL (note that you should NOT include a trailing slash!).  The next time you docker-compose up, the system will register itself using the URL that you put as the value of clientUrl

To connect to the VP Index, you need to add the indexer "ping" function to your FAIR Data Point.  To do this:

- Login to your FDP via the Web page
- Go to "settings"
- About halfway down the settings there is a "Ping" section.  Add the following URL to the "Ping":
    - https://index.vp.ejprarediseases.org/

Once you have done this, the metadata you have added to your site will be indexed in the VP Index on the next "ping" cycle (should be weekly, by default).  THE INDEX WILL LOOK FOR THE "VPDiscoverable" tag in the vpConnection property of whatever resource(s) metadata you want to be indexed by the platform.  e.g. if you have 5 datasets, but you only want 3 of them to be indexed by the VP, then you set the vpConnection property to "VPDiscoverable" for ONLY those three datasets (the others have no value for that property). In the metadata editor of the FDP web page, this is done via a dropdown menu.

If you want to force re-indexing, you can shut-down (docker-compose down) and restart your FDP.  Alternatively, you can force a re-indexing by making the following `curl` command:

```
curl -X POST https://index.vp.ejprarediseases.org/ -H "Content-Type: application/json" -d
{"clientUrl": "https://my.perma-uri.address.here/}
```
(you cannot use your localhost address for this call)


###  IGNORE THIS FOR THE MOMENT

####These instructions are under review.  Please use them only for general reference purposes.

__Full instructions for modifying your default FAIR-in-a-box to match the schema requirements for the Virtual Platform can be found here:  https://github.com/ejp-rd-vp/FDP-Configuration__
