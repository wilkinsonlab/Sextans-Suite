# One-off container that configures a running FDP with the Health-RI schema.
# Same base image as the ERDERA configuration container (ERDERA_Base), so there is no extra
# base image to scan. The full ruby image already has the compilers that native gems need.
FROM ruby:3.2-bookworm

ENV LANG="C.UTF-8" LC_ALL="C.UTF-8"

WORKDIR /app

COPY Gemfile ./
RUN bundle install --jobs 4 --retry 3

COPY do_healthri_configuration.rb Properties.yaml fdp-root-metadata-service.ttl ./
COPY Resource.ttl Dataset.ttl Catalog.ttl Distribution.ttl DatasetSeries.ttl DataService.ttl TableGroup.ttl ./

# Run as a non-root, unprivileged user.
RUN useradd -u 1000 -m healthri && chown -R healthri:healthri /app
USER healthri

ENTRYPOINT ["ruby", "do_healthri_configuration.rb"]
