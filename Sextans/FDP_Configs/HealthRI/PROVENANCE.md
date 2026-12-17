# Provenance of these files

Local reference copy of the **Health-RI Core metadata schema v2.1.0**, FAIR Data Point SHACL bundles.

- Source: <https://github.com/Health-RI/health-ri-metadata>, folder `Formalisation(shacl)/Core/FairDataPointShape/`
  (all files), plus `Formalisation(shacl)/Core/Properties.yaml` (the FDP schema/resource wiring those bundles are
  published with).
- Pinned to commit `c61ccb2415eeb4b1a803b05c3faacd4e4474e308` on `master` (2026-11-20, "Promote the Health-RI
  metadata schema v2.1.0 to master (#298)").
- Downloaded 2026-12-01. Files are unmodified.
- Licence: CC-BY-4.0, © Health-RI and the contributors to health-ri-metadata.

The upstream repository also has `PiecesShape/` (the individual shapes these bundles are assembled from) and
`ValidationShape/` (validation shapes). Neither is copied here.

## Files added for Sextans (not from Health-RI)

The configuration tooling that loads these bundles into a Sextans Sight FDP, by following
`Properties.yaml` (added 2026-12-17):

- `run-healthri-configuration.sh`, `docker-compose.yml`, `Dockerfile`, `Gemfile`,
  `do_healthri_configuration.rb`: the same pattern as `../ERDERA_Base/`.
- `fdp-root-metadata-service.ttl`: the shape for the FDP's own root record, loaded as the "Metadata
  Service" schema so that the root is no longer typed `dcat:DataService` (see the comment in the
  file). Same content as `../ERDERA_Base/Schemas/metadata-service.shacl`.

To move to a newer Health-RI release, replace the bundles and `Properties.yaml` from the new tag,
update this file, and check that every schema and resource in `Properties.yaml` has an entry in the
`SCHEMAS` and `RESOURCES` tables of `do_healthri_configuration.rb` (the script stops if one is missing).
