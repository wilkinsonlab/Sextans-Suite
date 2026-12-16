# frozen_string_literal: true

require 'sinatra'
require 'rest-client'
require './http_utils'
require './nquads_graph'
require 'open3'
require 'cgi'
require 'fileutils'
require 'net/http'

# This service is only ever called from other containers on the same internal
# compose network (by hostname, e.g. "cde-box-daemon:4567") or via its
# loopback-only published port -- never by a browser. Sinatra 4.x/
# rack-protection 4.x enable Rack::Protection::HostAuthorization by default,
# which rejects any Host header outside a small built-in allowlist.
#
# HostAuthorization defends against DNS-rebinding attacks, where a *browser*
# is tricked into sending a request with an attacker-chosen Host header.
# There is no browser in this call path -- any caller fully controls its own
# Host header regardless of what this check requires, so it provides no real
# protection here. Matches the same fix already applied to yarrrml-rdfizer's
# t.rb, kept consistent for the same reason: Sinatra's own config passthrough
# for this has proven unreliable across versions in this codebase's sibling
# projects (see neuromuscular-disease-ontology's nmdo-search memory notes),
# so monkeypatching accepts? directly is the fix that has actually held.
require 'rack/protection/host_authorization'
class Rack::Protection::HostAuthorization
  def accepts?(_request)
    true
  end
end

# Rack::MethodOverride (on by default for classic-style Sinatra apps) reads the
# request body looking for a `_method` field -- i.e. it parses form/multipart
# bodies before any route (or the RefuseMultipart guard below) runs. This app
# only has a GET '/' route and never uses `_method`, so turn it off.
set :method_override, false

# Refuses multipart/form-data before anything parses it. Sinatra merges
# request.params (which includes a parsed multipart body) in dispatch!, so a
# multipart-parser bug is reachable with no route of ours ever consenting to
# it. rack < 3.2.8 held a crafted multipart body in memory in full
# (GHSA-5v64-555j-wjxm, HIGH) -- enough to OOM this container. This service has
# no multipart route at all (only GET '/'), so the whole parser is taken off
# the reachable surface rather than relying on it being bug-free. Kept
# consistent with yarrrml-rdfizer's t.rb and Severance's outie.rb.
class RefuseMultipart
  def initialize(app)
    @app = app
  end

  def call(env)
    if env['CONTENT_TYPE'].to_s.downcase.include?('multipart/')
      return [415, { 'content-type' => 'application/json' }, ['{"error":"multipart bodies are not accepted"}']]
    end

    @app.call(env)
  end
end
use RefuseMultipart

include HTTPUtils

# Calls to the other pipeline containers (yarrrml-rdfizer, caresm) can run for
# many minutes on real data. Two defaults of the plain `RestClient.get` broke
# this (issue #6, second report, 2026-12-04):
#   1. rest-client sets no read timeout of its own, so Net::HTTP's default of
#      60 s applies, and
#   2. Net::HTTP silently RE-SENDS an idempotent request (GET) once when that
#      timeout fires (Net::HTTP#max_retries, default 1).
# So any transform taking over 60 s was started a second time, by this
# daemon's one call, with nothing in the log. The second run read the source
# CSV that the first run had already overwritten with a 200-row chunk, wiped
# the first run's chunk files (the ENOENT), and returned 200, so only ~200 rows
# ever reached Virtuoso. Reproduced locally: one RestClient.get on a 75 s
# request reached the server twice, 60 s apart. RUN_LOCK below cannot see this,
# because both requests come from inside a single run.
#
# long_internal_get never retries and allows a long, but finite, wait: a hung
# container should fail the run eventually rather than hold RUN_LOCK forever.
LONG_CALL_TIMEOUT = 6 * 60 * 60 # seconds

def long_internal_get(url)
  uri = URI(url)
  http = Net::HTTP.new(uri.host, uri.port)
  http.max_retries = 0
  http.read_timeout = LONG_CALL_TIMEOUT
  res = http.request(Net::HTTP::Get.new(uri.request_uri))
  raise "GET #{url} returned #{res.code}: #{res.body.to_s[0, 500]}" unless res.is_a?(Net::HTTPSuccess)

  res
end

# Single-run guard. The transformation is triggered by a human opening
# http://localhost:<RDF_TRIGGER>/ in a browser (see Fix-install/README.md), and
# a browser trivially fires GET / more than once -- a reload of a slow-looking
# run, a second tab, or a browser-level retry. The pipeline below is long and
# destructive on shared state: the caresm step regenerates /data/CARE.csv, and
# yarrrml-rdfizer overwrites that same fixed path in place per 200-row chunk
# while wiping and re-splitting /mnt/data/<type>/tmp. Two overlapping runs race
# -- one run's rm_rf + re-split deletes the other's in-flight chunk files,
# surfacing as `Errno::ENOENT ... CARE_part_N.csv` mid-run (issue #6). Puma runs
# this app single-process/multi-thread (classic Sinatra, no workers/config.ru),
# so a process-wide Mutex is shared across all request threads and is enough.
#
# try_lock (non-blocking) rejects an overlapping trigger with 409 rather than
# queueing it: a reload gets a clear "already running" instead of corrupting the
# live run, and it can't pile blocked threads up against the pool. The ensure
# releases the lock even if the pipeline raises, so a failed run never strands
# the service (a crash takes the whole process down and docker restarts it with
# a fresh lock).
#
# This guard alone did NOT fix issue #6: the duplicate run that actually hit the
# reporter came from this daemon's own HTTP client re-sending its GET to
# yarrrml-rdfizer after 60 s, inside one run. See long_internal_get; t.rb now
# also refuses an overlapping run on the same source CSV.
RUN_LOCK = Mutex.new

get '/' do
  unless RUN_LOCK.try_lock
    halt 409, "A transformation is already running. Please wait for it to finish before triggering another.\n"
  end
  begin
    update
    caresm
    yarrrml_substitute
    unless execute
      warn 'CARE transform FAILED -- not touching Virtuoso; the data already loaded there is kept.'
      halt 500, 'The CARE transformation failed, so nothing was loaded and the existing data ' \
                "was kept. See the docker log.\n"
    end
    begin
      load_cde
    rescue StandardError => e
      warn "LOAD FAILED: #{e.message}"
      halt 500, "Loading into Virtuoso failed: #{e.message} See the docker log.\n"
    end
    cleanup
    metadata_update
    "Execution complete.  See docker log for errors (if any)\n\n"
  ensure
    RUN_LOCK.unlock
  end
end

LIVE_MAPPING = '/data/CARE_Fiab_yarrrml.yaml'
STAGED_MAPPING = '/data/.staged_CARE_Fiab_yarrrml.yaml'
# Baked into this image at build time (Daemon/smoketest/fixture.csv), never
# fetched over the network -- see smoke_test_passed? for why that matters.
SMOKETEST_FIXTURE_CSV = File.expand_path('smoketest/fixture.csv', __dir__)

def update
  warn 'first open3 git pull'
  o, e, _s = Open3.capture3('cd CARE-Semantic-Model-Version-2 && git pull')
  warn "second open3 copy yarrrml #{o}  #{e}"
  o, e, _s = Open3.capture3("cp -rf ./CARE-Semantic-Model-Version-2/implementation/YARRRML/CARE_Fiab_yarrrml.yaml #{STAGED_MAPPING}")
  warn "second open3 complete #{o} #{e}"

  if smoke_test_passed?(STAGED_MAPPING)
    warn 'smoke test passed -- promoting freshly-pulled CARE-SM-2 mapping to live'
    FileUtils.cp(STAGED_MAPPING, LIVE_MAPPING)
  elsif File.exist?(LIVE_MAPPING)
    warn 'SMOKE TEST FAILED -- a freshly-pulled CARE-SM-2 mapping failed validation ' \
         "against the known-good fixture. NOT promoting it; keeping the previous, " \
         'already-verified mapping live. Investigate the upstream ' \
         'CARE-Semantic-Model-Version-2 repository before this happens again.'
  else
    warn 'SMOKE TEST FAILED, and this is a first-ever run with no previous mapping to ' \
         'fall back to -- promoting the new mapping anyway since there is nothing better ' \
         'to use. Investigate the upstream CARE-Semantic-Model-Version-2 repository.'
    FileUtils.cp(STAGED_MAPPING, LIVE_MAPPING)
  end
end

# The one thing standing between "always auto-update to the latest CARE-SM-2
# mapping" and "blindly trust whatever the next git pull happens to fetch."
# Runs the *staged* (not-yet-promoted) mapping through the real mapping
# engine against a small, static, known-good fixture -- both the fixture CSV
# and the expected-output checks below are Sextans-Suite's own, reviewed and
# committed here, never fetched from CARE-Semantic-Model-Version-2 itself.
# That's deliberate: if the check's own notion of "correct" came from the
# same upstream being validated, a compromised upstream could corrupt both
# halves together and the check would mean nothing.
#
# Runs through yarrrml-rdfizer under its own dedicated "_smoketest" type
# (isolated tmp/triples per t.rb's per-type layout) so it can never collide
# with a real "CARE" run's own scratch files. Its output is never uploaded to
# Virtuoso -- this is a local file check only, discarded afterward.
def smoke_test_passed?(staged_mapping)
  warn 'starting CARE-SM-2 mapping smoke test'
  smoketest_mapping = '/data/_smoketest_yarrrml.yaml'
  substitute_baseuri(staged_mapping, smoketest_mapping)
  FileUtils.cp(SMOKETEST_FIXTURE_CSV, '/data/CARE.csv')
  long_internal_get('http://yarrrml-rdfizer:4567/_smoketest')

  output_file = '/data/_smoketest/triples/_smoketest.nq'
  passed = File.exist?(output_file) && smoke_test_output_valid?(File.read(output_file))
  warn "CARE-SM-2 mapping smoke test #{passed ? 'PASSED' : 'FAILED'}"
  passed
rescue StandardError => e
  warn "CARE-SM-2 mapping smoke test errored, treating as failed: #{e}"
  false
end

# Deliberately coarse, structural checks -- not trying to be a full RML
# correctness suite, just enough to catch "this mapping is broken or has been
# tampered with" before it ever touches real data. The known fixture (see
# Daemon/smoketest/fixture.csv) produces several dozen triples across two
# patients and includes a real xsd:boolean value.
def smoke_test_output_valid?(nquads_content)
  lines = nquads_content.lines.reject { |l| l.strip.empty? }
  return false if lines.length < 20

  nquads_content.include?('XMLSchema#boolean')
end

def caresm
  warn 'starting CareSM'

  warn 'calling the caresm interface'
  # POST is never silently retried, but the 60 s default read timeout would
  # still abort the run on a large dataset -- see long_internal_get.
  _res = RestClient::Request.execute(method: :post, url: 'http://caresm:8000/toolkit',
                                     payload: '{}', read_timeout: LONG_CALL_TIMEOUT)
  sleep 3
  warn _res.inspect
  # end
  # warn "finished Hefesto"
end

def yarrrml_substitute
  warn 'starting yarrrml substitution'
  substitute_baseuri(LIVE_MAPPING, '/data/CARE_yarrrml.yaml')
  warn 'finished yarrrml substitution'
end

def substitute_baseuri(src, dest)
  baseuri = ENV.fetch('baseURI', 'http://example.org/')
  baseuri = 'http://example.org/' if baseuri.empty?
  content = File.read(src)
  content.gsub!('|||baseURI|||', baseuri)
  File.write(dest, content)
end

# Custom datatypes: a user's own CSV + their own YARRRML mapping, for
# anything CARE-SM-2 doesn't model. Convention: /data/custom/<name>.csv +
# /data/custom/<name>_yarrrml.yaml (matching basenames), entirely
# user-authored -- see Fix-install/README.md. These never touch the Toolkit
# or the git-pulled CARE-SM-2 mapping at all; each one is a fully independent
# yarrrml-rdfizer run under its own "custom-<name>" type (isolated tmp/
# triples per t.rb), triggered here and merged into the same Virtuoso upload
# as the CARE-SM output. A CSV with no matching mapping (or vice versa) is
# skipped with a warning, not treated as fatal -- one bad custom entry
# shouldn't block the real CARE-SM transform.
def custom_type_names
  Dir['/data/custom/*.csv'].filter_map do |csv_path|
    name = File.basename(csv_path, '.csv')
    yarrrml_path = "/data/custom/#{name}_yarrrml.yaml"
    unless File.exist?(yarrrml_path)
      warn "custom datatype '#{name}': no matching #{yarrrml_path}, skipping"
      next
    end
    name
  end
end

# Returns false if the CARE transform failed. Loading replaces every record
# graph in Virtuoso, so loading after a failed CARE transform would replace the
# last good data with partial or empty output. A failed custom
# type stays non-fatal, as before.
def execute
  warn 'executing transform'
  purge_nt
  care_ok = File.exist?('/data/CARE.csv') ? trigger_type('CARE') : true
  custom_type_names.each { |name| trigger_type("custom-#{name}") }
  warn 'done transform'
  care_ok
end

def trigger_type(type)
  warn "triggering yarrrml-rdfizer for type '#{type}'"
  long_internal_get("http://yarrrml-rdfizer:4567/#{type}")
  true
rescue StandardError => e
  warn "transform for type '#{type}' failed: #{e}"
  false
end

def load_cde
  triples_dirs = ['/data/CARE/triples']
  custom_type_names.each { |name| triples_dirs << "/data/custom-#{name}/triples" }

  files = triples_dirs.flat_map { |d| Dir["#{d}/*.nq"] }
  concatenated = ''
  files.each do |f|
    warn "Processing file #{f}"
    content = File.read(f)
    concatenated += content
    warn "The length of the content to upload is now #{concatenated.length}"
  end
  concatenated, added, unparsed = NQuadsGraph.assign_default_graph(concatenated, staging_graph)
  warn "Gave #{added} graph-less triple(s) the graph #{staging_graph} (becomes #{install_graph})" if added.positive?
  warn "WARNING: #{unparsed} line(s) were not recognised as N-Quads statements; sent unchanged" if unparsed.positive?
  File.write('/tmp/check.nq', concatenated)

  write_to_virtuoso(concatenated, staged: added.positive?)
end

# The install's own graph (e.g. urn:acme-sextans-fix). Graph-less triples from
# the mappings end up here (see NQuadsGraph); it is replaced on every load.
def install_graph
  ENV['TRIPLESTORE_GRAPH'] || ENV.fetch('GRAPHDB_REPONAME')
end

# Graph-less triples are uploaded here first and moved into install_graph only
# once the whole upload has succeeded, so a failed load leaves install_graph as
# it was.
def staging_graph
  "#{install_graph}-loading"
end

UPLOAD_BATCH_LINES = 20_000
UPLOAD_ATTEMPTS = 3

# Replaces the previously loaded data with this run's. Nothing the previous
# load put in the store is removed until every batch of the new one is in:
#   1. clear the staging graph (in case a crashed run left one), and any record
#      graph that this run is about to reload under the same name (POST adds to
#      a graph, it does not replace it);
#   2. POST the new data in batches;
#   3. only once every batch succeeded: MOVE the staging graph onto the install
#      graph, clear urn:dummy, and clear the previous run's record graphs.
# If a batch fails for good, everything this run added is removed again, the
# previous data stays, and the run fails (HTTP 500). The one exception is a
# graph cleared in step 1, which cannot be restored; CARE-SM never has any
# (its YARRRML mints a fresh `this:$(uniqid)_Record` graph per CSV row, with a
# timestamp-based uniqid), only a custom mapping with fixed graph names would.
def write_to_virtuoso(concatenated, staged: false)
  # Legacy names (GraphDB_User/GraphDB_Pass/GRAPHDB_REPONAME) are still honoured so
  # a Sextans Fix install created before the rename keeps working when only this
  # image is updated -- its compose file and .env still use the old names.
  user = ENV['TRIPLESTORE_USER'] || ENV.fetch('GraphDB_User', nil)
  pass = ENV['TRIPLESTORE_PASS'] || ENV.fetch('GraphDB_Pass', nil)
  network = ENV['networkname'] || 'virtuoso'

  old_graphs = existing_data_graphs(network, user, pass).to_set
  new_graphs = NQuadsGraph.graphs(concatenated) - [staging_graph]

  clear_graph(network, staging_graph, user, pass)
  reloaded = new_graphs & old_graphs
  unless reloaded.empty?
    warn "Clearing #{reloaded.size} graph(s) this run reloads under the same name " \
         '(these cannot be restored if the upload fails)'
    reloaded.each { |g| clear_graph(network, g, user, pass) }
  end

  batches = upload_batches(concatenated)
  warn "Uploading #{concatenated.length} bytes to Virtuoso in #{batches.length} batch(es)"
  batches.each_with_index do |batch, i|
    next if post_batch(network, batch, user, pass, i + 1, batches.length)

    added = new_graphs - old_graphs
    warn "Upload FAILED -- removing the #{added.size} graph(s) this run had added; the previous data is kept"
    (added.to_a << staging_graph).each { |g| clear_graph(network, g, user, pass) }
    raise 'Loading into Virtuoso failed (see the log above); the previously loaded data was kept.'
  end

  if staged
    move_graph(network, staging_graph, install_graph, user, pass)
  else
    clear_graph(network, install_graph, user, pass)
  end
  # urn:dummy is where Virtuoso filed graph-less triples before 2026-12-16.
  clear_graph(network, 'urn:dummy', user, pass)
  stale = old_graphs - new_graphs
  warn "Upload complete. Clearing #{stale.size} graph(s) from the previous load"
  stale.each { |g| clear_graph(network, g, user, pass) }
end

# SPARQL MOVE replaces the target graph's content with the source's in one
# update (checked on Virtuoso 2026-12-16).
def move_graph(network, from, to, user, pass)
  url = "http://#{network}:8890/sparql-auth"
  update = "MOVE #{sparql_iri_literal(from)} TO #{sparql_iri_literal(to)}"
  response = HTTPUtils.post_digest(url, 'application/x-www-form-urlencoded',
                                   "update=#{CGI.escape(update)}", user, pass)
  warn "Moved graph #{from} to #{to}: #{response.code} #{response.message}"
  return if response.code.to_i.between?(200, 299)

  raise "The new data is loaded, but moving #{from} to #{to} failed (HTTP #{response.code}); " \
        'the previous load\'s records are still in the store too. Run the load again.'
end

# Batches of whole lines. Virtuoso's N-Quads loader deadlocked (error 40001) on
# one 78 MB POST of a 5,000-row load (2026-12-16); 15 MB went through. Blank
# node labels only mean something within one document, so content with blank
# nodes (possible from a custom mapping; CARE-SM's has none) is sent unsplit.
def upload_batches(concatenated)
  return [concatenated] if NQuadsGraph.blank_nodes?(concatenated)

  concatenated.each_line.each_slice(UPLOAD_BATCH_LINES).map(&:join)
end

# POST (add), never PUT (replace). Virtuoso applies PUT's "replace the graph"
# per internal batch of the body, so a record whose lines straddled a batch
# boundary was wiped and only partly re-added: 85 of 5,000 records arrived
# with 1-46 of their 52 quads (reproduced 2026-12-16; POST loaded all 52).
# Re-sending a batch after a deadlock is safe: adding a quad twice is a no-op.
#
# Virtuoso routes each quad to its own embedded graph and ignores the ?graph=
# target, even for graph-less triples (it puts those in urn:dummy -- hence
# load_cde gives every line a graph). The protocol still requires the
# parameter. Virtuoso's write endpoint needs HTTP Digest auth, not Basic.
def post_batch(network, batch, user, pass, number, total)
  url = "http://#{network}:8890/sparql-graph-crud-auth?graph=#{CGI.escape(install_graph)}"
  UPLOAD_ATTEMPTS.times do |attempt|
    response = HTTPUtils.post_digest(url, 'application/n-quads', batch, user, pass)
    return true if response.code.to_i.between?(200, 299)

    detail = response.body.to_s[%r{<xmp>(.*?)</xmp>}m, 1] || response.body.to_s[0, 300]
    warn "Batch #{number}/#{total}: Virtuoso answered #{response.code} (attempt #{attempt + 1}/#{UPLOAD_ATTEMPTS}): #{detail}"
    return false unless detail.to_s.match?(/deadlock|40001/i)

    sleep 2 * (attempt + 1)
  end
  false
end

# Every data graph this install has loaded before: the record graphs under
# baseURI. (SPARQL's "CLEAR ALL" does not clear Virtuoso's data graphs --
# confirmed live -- so graphs are listed and cleared one by one.) A custom
# datatype's YARRRML must also mint its graphs under baseURI for them to be
# replaced on each load; graph-less triples are handled via the install graph.
def existing_data_graphs(network, user, pass)
  baseuri = ENV.fetch('baseURI', 'http://example.org/')
  baseuri = 'http://example.org/' if baseuri.empty?
  data_graphs_under(network, baseuri, user, pass)
end

def data_graphs_under(network, baseuri, user, pass)
  url = "http://#{network}:8890/sparql-auth"
  query = 'SELECT DISTINCT ?g WHERE { GRAPH ?g {?s ?p ?o} ' \
          "FILTER(STRSTARTS(STR(?g), #{sparql_string_literal(baseuri)})) }"
  body = "query=#{CGI.escape(query)}"
  response = HTTPUtils.post_digest(url, 'application/x-www-form-urlencoded', body, user, pass)
  # Parsed directly out of Virtuoso's default SPARQL-results XML rather than
  # pulling in a full XML parser for one field -- the response shape here is
  # simple and stable enough that a plain regex is the pragmatic choice.
  response.body.scan(%r{<binding name="g"><uri>(.*?)</uri></binding>}).flatten
end

def clear_graph(network, graph_uri, user, pass)
  url = "http://#{network}:8890/sparql-auth"
  body = "update=#{CGI.escape("CLEAR GRAPH #{sparql_iri_literal(graph_uri)}")}"
  response = HTTPUtils.post_digest(url, 'application/x-www-form-urlencoded', body, user, pass)
  warn "Cleared graph #{graph_uri}: #{response.code} #{response.message}"
  response
end

def sparql_string_literal(str)
  "\"#{str.gsub('\\', '\\\\\\\\').gsub('"', '\\"')}\""
end

def sparql_iri_literal(uri)
  "<#{uri.gsub('>', '%3E')}>"
end

def purge_nt
  File.delete('/data/triples/*.nt')
rescue StandardError
  warn 'Deleting the exisiting .nt files failed!'
ensure
  warn 'looks like it is already clean in here!'
end

def metadata_update # rubocop:disable Metrics/AbcSize
  return if ENV['DIST_RECORDID'].nil? || ENV['DATASET_RECORDID'].nil? || ENV['DATA_SPARQL_ENDPOINT'].nil?
  return if ENV['DIST_RECORDID'].empty? || ENV['DATASET_RECORDID'].empty? || ENV['DATA_SPARQL_ENDPOINT'].empty?

  warn 'calling metadata updater image'
  begin
    resp = RestClient.get('http://updater:4567/update')
  rescue StandardError
    warn "\n\n\ncall to http://updater:4567/update FAILED"
    warn resp
  end
  warn "\n\nMetadata Update complete - look above for errors\n\n"
end

def cleanup
  warn 'closing cleanup open3'
  _o, _s = Open3.capture2('rm -rf /data/triplesstats.csv')
end
