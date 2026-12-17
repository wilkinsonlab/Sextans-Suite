require 'json'
require 'yaml'
require 'rest-client'
require 'fdp_client'

# Configures a freshly installed FAIR Data Point with the Health-RI Core metadata schema v2.1.0
# (the SHACL bundles in this folder, wired up as described in Properties.yaml), and stops the FDP
# typing its own root record as a dcat:DataService.
#
# Unlike the ERDERA script, this one can be run again: it overwrites schemas that exist (the FDP
# gives each a new patch version), creates resources only if they are missing, and adds child
# links only if they are missing.

DCAT = 'http://www.w3.org/ns/dcat#'.freeze
FDPO = 'https://w3id.org/fdp/fdp-o#'.freeze

# Each Health-RI schema's bundle file and URL prefix. (The FDP works out a schema's target
# classes from its SHACL, so they are not set here.)
SCHEMAS = {
  'Resource' => { file: 'Resource.ttl', prefix: 'resource' },
  'Dataset' => { file: 'Dataset.ttl', prefix: 'dataset' },
  'Catalog' => { file: 'Catalog.ttl', prefix: 'catalog' },
  'Distribution' => { file: 'Distribution.ttl', prefix: 'distribution' },
  'Dataset Series' => { file: 'DatasetSeries.ttl', prefix: 'datasetseries' },
  'Data Service' => { file: 'DataService.ttl', prefix: 'dataservice' },
  'Table Group' => { file: 'TableGroup.ttl', prefix: 'tablegroup' }
}.freeze

# URL prefix and list title for each new resource definition in Properties.yaml.
RESOURCES = {
  'Analytics Distribution' => { prefix: 'analytics', list_title: 'Analytics Distributions' },
  'Dataset Series' => { prefix: 'datasetseries', list_title: 'Dataset Series' },
  'Sample Distribution' => { prefix: 'sample', list_title: 'Sample Distributions' },
  'Variable' => { prefix: 'variable', list_title: 'Variables' },
  'Data Service' => { prefix: 'dataservice', list_title: 'Data Services' }
}.freeze

puts 'This script configures a running Sextans Sight FDP with the Health-RI Core metadata schema v2.1.0.'
puts 'It overwrites the Resource, Dataset, Catalog, Distribution and Data Service schemas, adds the Dataset Series'
puts 'and Table Group schemas and the resource definitions Health-RI uses, and stops the FDP typing its own'
puts 'root record as a dcat:DataService.'

port = ENV['FDP_PORT'] || begin
  puts 'What port did you choose for the FDP? (e.g. 8000):'
  $stdin.gets.to_s.chomp
end
abort 'must provide a port' if port.to_s.empty?

email = ENV['FDP_EMAIL'] || 'albert.einstein@example.com'
password = ENV['FDP_PASSWORD'] || 'password'
base_url = "http://localhost:#{port}"
here = __dir__
props = YAML.load_file(File.join(here, 'Properties.yaml'))

fdp = FDP::Client.new(base_url: base_url, email: email, password: password)
json_headers = fdp.headers

# The gem does not read a schema's abstractSchema flag, so writing a schema back would make the
# stock (abstract) Resource schema concrete. Read the stored flags so they can be kept.
def stored_schema_flags(fdp, json_headers)
  JSON.parse(RestClient.get("#{fdp.base_url}/metadata-schemas", json_headers).body)
      .to_h { |s| [s['name'], (s['latest'] || {})['abstractSchema'] == true] }
end

def find_schema(fdp, name)
  fdp.retrieve_current_schemas.find { |s| s.name == name }
end

# parentChild in Properties.yaml lists children under each parent; turn it round.
parents_of = Hash.new { |h, k| h[k] = [] }
(props['parentChild'] || {}).each do |parent, children|
  children.each { |child| parents_of[child] << parent }
end

# 1. Schemas, in Properties.yaml order (Resource first, so the others can extend it).
abstract_flags = stored_schema_flags(fdp, json_headers)
props['schemasToPublish'].each do |name|
  spec = SCHEMAS.fetch(name) { abort "No settings for schema '#{name}' in this script" }
  definition = File.read(File.join(here, spec[:file]))
  parent_uuids = parents_of[name].map do |parent|
    (find_schema(fdp, parent) || abort("Parent schema '#{parent}' of '#{name}' not found")).uuid
  end
  description = "Health-RI Core metadata schema v#{props['schemaVersion']}: #{name}"

  schema = find_schema(fdp, name)
  if schema
    schema.definition = definition
    schema.description = description
    schema.label = name
    schema.prefix = spec[:prefix]
    schema.parents = parent_uuids
    schema.abstractschema = abstract_flags.fetch(name, false)
  else
    schema = FDP::Schema.new(client: fdp, name: name, label: name, description: description,
                             definition: definition, prefix: spec[:prefix], version: '1.0.0',
                             targetclasses: [], parents: parent_uuids)
  end
  puts "\nSchema '#{name}': extends #{parents_of[name].empty? ? 'nothing' : parents_of[name].join(', ')}"
  schema.write_to_fdp(client: fdp) || abort("Writing schema '#{name}' failed (see above)")
end

# 2. The FDP's own record. Stock FDP: FAIR Data Point extends Metadata Service, which extends
# Data Service, which extends Resource, so the root is typed dcat:DataService and dcat:Resource
# (and, after step 1, would have to satisfy the Health-RI Data Service shape). Metadata Service
# now extends nothing and carries the root's own fields (fdp-root-metadata-service.ttl).
metadata_service = find_schema(fdp, 'Metadata Service') || abort("Schema 'Metadata Service' not found")
metadata_service.definition = File.read(File.join(here, 'fdp-root-metadata-service.ttl'))
metadata_service.description = 'The FAIR Data Point itself (Sextans; not a dcat:DataService)'
metadata_service.parents = []
metadata_service.abstractschema = abstract_flags.fetch('Metadata Service', false)
puts "\nSchema 'Metadata Service': extends nothing"
metadata_service.write_to_fdp(client: fdp) || abort("Writing schema 'Metadata Service' failed (see above)")

# 3. Resource definitions, each linked from its parent resource.
props['resources'].each do |name, spec|
  settings = RESOURCES.fetch(name) { abort "No settings for resource '#{name}' in this script" }
  schema_uuid = fdp.list_current_schemas.dig(spec['schema'], 'uuid') ||
                abort("Schema '#{spec['schema']}' for resource '#{name}' not found")

  resource = fdp.retrieve_current_resources.find { |r| r.name == name }
  if resource
    puts "\nResource '#{name}' already exists"
  else
    resource = FDP::Resource.new(client: fdp, name: name, prefix: settings[:prefix], schemas: [schema_uuid],
                                 description: "Health-RI Core metadata schema v#{props['schemaVersion']}: #{name}")
    resource.write_to_fdp(client: fdp) || abort("Creating resource '#{name}' failed (see above)")
  end

  parent = fdp.retrieve_current_resources.find { |r| r.name == spec['parentResource'] } ||
           abort("Parent resource '#{spec['parentResource']}' of '#{name}' not found")
  if parent.children.any? { |c| c.key == [resource.uuid, spec['parentRelationIri']] }
    puts "'#{parent.name}' already links to '#{name}'"
    next
  end

  parent.children << FDP::ResourceChild.new(resourceDefinitionUuid: resource.uuid,
                                            relationUri: spec['parentRelationIri'],
                                            listViewTitle: settings[:list_title])
  puts "Linking '#{parent.name}' -> '#{name}' with #{spec['parentRelationIri']}"
  parent.write_to_fdp(client: fdp) || abort("Updating resource '#{parent.name}' failed (see above)")
end

# 4. The root record keeps the types it was given at install time until it is saved again, and
# the FDP recomputes them from the schemas on every save. So save it again, minus the old types:
# the FDP checks a record against every published shape whose target class the record mentions,
# so a root still saying "dcat:DataService" would fail the Health-RI Data Service shape, and its
# publisher, typed foaf:Agent at install time, the Health-RI Agent shape (which needs an
# identifier, homepage and email the install does not provide).
OLD_ROOT_TYPES = ["#{DCAT}DataService", "#{DCAT}Resource", 'http://xmlns.com/foaf/0.1/Agent'].freeze
jsonld_headers = { Authorization: "Bearer #{fdp.token}", accept: 'application/ld+json',
                   content_type: 'application/ld+json' }

def root_node(graph)
  graph = graph['@graph'] if graph.is_a?(Hash) && graph['@graph']
  Array(graph).find { |n| Array(n['@type']).include?("#{FDPO}FAIRDataPoint") } || {}
end

root_graph = JSON.parse(RestClient.get("#{base_url}/", jsonld_headers).body)
Array(root_graph.is_a?(Hash) ? root_graph['@graph'] || [root_graph] : root_graph).each do |node|
  next unless node['@type']

  node['@type'] = Array(node['@type']) - OLD_ROOT_TYPES
  node.delete('@type') if node['@type'].empty?
end
begin
  RestClient.put("#{base_url}/", root_graph.to_json, jsonld_headers)
rescue RestClient::ExceptionWithResponse => e
  abort "Re-saving the FDP root record failed (HTTP #{e.response.code}): #{e.response.body}"
end

root = root_node(JSON.parse(RestClient.get("#{base_url}/", accept: 'application/ld+json').body))
types = Array(root['@type'])
puts "\nFDP root record #{root['@id']} is now typed:"
types.each { |t| puts "  #{t}" }
if types.include?("#{DCAT}DataService")
  abort 'The root is still typed dcat:DataService: please report this.'
end

puts "\nDone. The FDP now uses the Health-RI Core metadata schema v#{props['schemaVersion']}."
