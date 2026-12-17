require 'rest-client'
require 'json'
require 'fdp_client'

puts 'This is the configuration script for the ERDERA FDP base configuration. It will overwrite the existing Resource, Dataset, Data Service, Distribution, and Catalog schemas with new definitions specific to ERDERA (Distribution no longer extends Resource), and it will create new Biobank, Patient Registry, and Guideline schemas. It will also create new resources for the Biobank, Patient Registry, Guideline, and two Data Services, and it will connect them to the Catalog and Distribution resources. Finally, it will stop the FDP typing its own root record as a dcat:DataService.'
puts 'This should be run immediately after installing Sextans Sight, and while the default user (albert.einstein) and password have not been modified.'
puts 'You should docker-compose up the Sextans Sight to make the FDP acgtive. It will configure the FDP that is running on localhost.'
puts 'During your Sextans Sight installation, you will have set the port for the FDP. Put that port into the docker run command'
# puts 'please enter the port number here (e.g. 8000):'
# port = gets.chomp

# At the top, after require statements
port = ENV['FDP_PORT'] || begin
  puts 'What port did you choose for the FDP? (e.g. 8000):'
  gets.chomp
end

email = ENV['FDP_EMAIL'] || 'albert.einstein@example.com'
password = ENV['FDP_PASSWORD'] || 'password'
abort 'must provide a port' unless port

base_url = "http://localhost:#{port}" # change this if your FDP is running on a different host or port
# email    = 'albert.einstein@example.com' # change this
# password = 'password' # change this
schema_base = './Schemas'

fdp = FDP::Client.new(base_url: base_url, email: email, password: password)

# create a quick lookup for schema uuids by name
uuids = fdp.list_current_schemas
puts "\nStarting Schemas:"
uuids.each do |name, definition|
  puts "#{name}: #{definition['uuid']}"
end

resources = fdp.retrieve_current_resources
puts "\nResource To Payload:"
resources.each do |resource|
  puts "resource name: #{resource.name} uuid: #{resource.uuid}"
end

schemaobjs = fdp.retrieve_current_schemas
puts "\nSchemas:"
schemaobjs.each do |schema|
  puts "schema name: #{schema.name}, uuid: #{schema.uuid}, version: #{schema.version}"
  # puts "definition: #{schema.definition}..."
end

# 1 Overwrite Resource Schema with new definition
begin
  schemaobjs.each do |schema|
    next unless schema.name == 'Resource'

    warn "RFEsource #{schema.uuid} #{schema.version}"

    schema.name = 'Resource'
    schema.description = 'A generic resource schema definition for ERDERA, based on the generic Resource shape but with added constraints and properties specific to ERDERA use cases'
    schema.prefix = 'resource'
    schema.label = 'ERDERA Resource'
    schema.definition = File.read("#{schema_base}/resource.shacl")
    schema.abstractschema = true # as in the stock FDP; the gem does not read this flag back
    warn "trying to overwrite existing schema with name: #{schema.name} and same UUID: #{schema.uuid}"
    schema.write_to_fdp(client: fdp)
    warn "version #{schema.version}"
  end
rescue StandardError
  warn 'ignoring error'
end

# 2 Overwrite DataService Schema with new
begin
  schemaobjs.each do |schema|
    next unless schema.name == 'Data Service'

    schema.name = 'Data Service'
    schema.description = 'A data service schema definition for ERDERA, based on the generic Data Service shape but with added constraints and properties specific to ERDERA use cases'
    schema.prefix = 'dataservice'
    schema.label = 'ERDERA Data Service'
    schema.definition = File.read("#{schema_base}/data-service.shacl")
    warn "trying to overwrite existing schema with new name: #{schema.name} and same UUID: #{schema.uuid}"
    schema.write_to_fdp(client: fdp)
  end
rescue StandardError
  warn 'ignoring error'
end

# 3 Overwrite Dataset Schema with new
begin
  schemaobjs.each do |schema|
    next unless schema.name == 'Dataset'

    schema.name = 'Dataset'
    schema.description = 'A dataset schema definition for ERDERA, based on the generic Dataset shape but with added constraints and properties specific to ERDERA use cases'
    schema.prefix = 'dataset'
    schema.label = 'ERDERA Dataset'
    schema.definition = File.read("#{schema_base}/dataset.shacl")
    warn "trying to overwrite existing schema with new name: #{schema.name} and same UUID: #{schema.uuid}"
    schema.write_to_fdp(client: fdp)
  end
rescue StandardError => e
  abort e.inspect
end

# 3a Overwrite Distribution Schema with new
# In DCAT 3, dcat:Distribution is NOT a subclass of dcat:Resource, so we also remove the stock
# FDP's Resource parent (parents = []). Otherwise every Distribution would have to satisfy the
# ERDERA Resource shape (theme, keyword, language, publisher, contactPoint, ...).
# distribution.shacl declares title/description/license (and the VP flag) itself instead.
begin
  schemaobjs.each do |schema|
    next unless schema.name == 'Distribution'

    schema.name = 'Distribution'
    schema.description = 'A distribution schema definition for ERDERA, aligned with the DCAT 3 Distribution class (does not extend Resource)'
    schema.prefix = 'distribution'
    schema.label = 'ERDERA Distribution'
    schema.definition = File.read("#{schema_base}/distribution.shacl")
    schema.parents = []
    warn "trying to overwrite existing schema with new name: #{schema.name} and same UUID: #{schema.uuid}"
    schema.write_to_fdp(client: fdp)
  end
rescue StandardError => e
  abort e.inspect
end

# 3b Overwrite Catalog Schema with new (keeps the stock Resource parent)
begin
  schemaobjs.each do |schema|
    next unless schema.name == 'Catalog'

    schema.name = 'Catalog'
    schema.description = 'A catalog schema definition for ERDERA, based on the generic Catalog shape'
    schema.prefix = 'catalog'
    schema.label = 'ERDERA Catalog'
    schema.definition = File.read("#{schema_base}/catalog.shacl")
    warn "trying to overwrite existing schema with new name: #{schema.name} and same UUID: #{schema.uuid}"
    schema.write_to_fdp(client: fdp)
  end
rescue StandardError => e
  abort e.inspect
end

uuids = fdp.list_current_schemas
resources = fdp.retrieve_current_resources
schemaobjs = fdp.retrieve_current_schemas

# 4 Create a Biobank Schema
begin
  biobank = FDP::Schema.new(client: fdp,
                            # targetclasses:, parents: [],
                            # children: [], uuid: nil, abstractschema: false)
                            name: 'Biobank',
                            description: 'A biobank schema definition for ERDERA',
                            version: '1.0.0', # must be major.minor.patch and must be incremented for each update
                            definition: File.read("#{schema_base}/biobank.shacl"),
                            prefix: 'biobank',
                            label: 'Biobank',
                            targetclasses: ['https://w3id.org/ejp-rd/vocabulary#Biobank'],
                            # A Biobank is a Dataset: extending Dataset (which extends Resource) types records as
                            # ejp:Biobank + dcat:Dataset + dcat:Resource and puts the Dataset fields in the form.
                            # biobank.shacl makes the (otherwise optional) health properties mandatory.
                            parents: [uuids['Dataset']['uuid']],
                            abstractschema: false)

  puts "\nBiobank Schema Payload:"
  puts JSON.pretty_generate(biobank.to_api_payload)

  biobank.write_to_fdp(client: fdp)
rescue StandardError
  warn 'ignoring error'
end

# refresh
uuids = fdp.list_current_schemas
resources = fdp.retrieve_current_resources

# 5 Create a Registry Schena
#
begin
  registry = FDP::Schema.new(client: fdp,
                             # targetclasses:, parents: [],
                             # children: [], uuid: nil, abstractschema: false)
                             name: 'Patient Registry',
                             description: 'A patient registry schema definition for ERDERA',
                             version: '1.0.0', # must be major.minor.patch and must be incremented for each update
                             definition: File.read("#{schema_base}/patient-registry.shacl"),
                             prefix: 'patientregistry',
                             label: 'Patient Registry',
                             targetclasses: ['https://w3id.org/ejp-rd/vocabulary#PatientRegistry'],
                             # A Patient Registry is a Dataset: see the Biobank comment above.
                             parents: [uuids['Dataset']['uuid']],
                             abstractschema: false)

  puts "\Registry Schema Payload:"
  puts JSON.pretty_generate(registry.to_api_payload)

  registry.write_to_fdp(client: fdp)
rescue StandardError
  warn 'ignoring error'
end

# refresh
uuids = fdp.list_current_schemas
resources = fdp.retrieve_current_resources

# 6 Create a Guideline Schena
#
begin
  guideline = FDP::Schema.new(client: fdp,
                              # targetclasses:, parents: [],
                              # children: [], uuid: nil, abstractschema: false)
                              name: 'Guideline',
                              description: 'A guideline schema definition for ERDERA',
                              version: '1.0.0', # must be major.minor.patch and must be incremented for each update
                              definition: File.read("#{schema_base}/guideline.shacl"),
                              prefix: 'guideline',
                              label: 'Guideline',
                              targetclasses: ['https://w3id.org/ejp-rd/vocabulary#Guideline'],
                              parents: [uuids['Resource']['uuid']], # inherit from the generic Resource shape
                              abstractschema: false)

  puts "\Guideline Schema Payload:"
  puts JSON.pretty_generate(guideline.to_api_payload)

  guideline.write_to_fdp(client: fdp)
rescue StandardError
  warn 'ignoring error'
end

# refresh
uuids = fdp.list_current_schemas
resources = fdp.retrieve_current_resources
schemaobjs = fdp.retrieve_current_schemas

###############################################   SCHEMAS DONE  ##############################################################

# Biobanks and Patient Registries are Datasets, so, like a Dataset, they can have Distributions
# (linked with dcat:distribution). Same list view as the stock Dataset -> Distribution child.
def distribution_child(resources)
  FDP::ResourceChild.new(
    resourceDefinitionUuid: resources.find { |r| r.name == 'Distribution' }.uuid,
    relationUri: 'http://www.w3.org/ns/dcat#distribution',
    listViewTitle: 'Distributions',
    listViewTagsUri: nil,
    listViewMetadata: [{ 'title' => 'Media Type', 'propertyUri' => 'http://www.w3.org/ns/dcat#mediaType' }]
  )
end

# 7  Create a Patient Registry Resource

# Resource Includes :name, :uuid, :schemas, :description, :prefix, :targeturis, :children, :external_links
# Child:  :resourceDefinitionUuid, :relationUri, :listViewTitle, :listViewTagsUri, :listViewMetadata
# External Link:  :url, :label, :description
#
begin
  resource = FDP::Resource.new(client: fdp,
                               name: 'ERDERA Patient Registry',
                               description: 'A patient registry resource for ERDERA FDPs, conforming to the Patient Registry schema',
                               prefix: 'patientregistry',
                               schemas: [uuids['Patient Registry']['uuid']],
                               targeturis: ['https://w3id.org/ejp-rd/vocabulary#PatientRegistry'],
                               children: [distribution_child(resources)])

  puts "\nPatient Registry Resource Payload:"
  puts JSON.pretty_generate(resource.to_api_payload)

  resource.write_to_fdp(client: fdp)
rescue StandardError
  warn 'ignoring error'
end
# 8  Create a Biobank Resource
# Resource Includes :name, :uuid, :schemas, :description, :prefix, :targeturis, :children, :external_links
# Child:  :resourceDefinitionUuid, :relationUri, :listViewTitle, :listViewTagsUri, :listViewMetadata
# External Link:  :url, :label, :description

begin
  resource = FDP::Resource.new(client: fdp,
                               name: 'ERDERA Biobank',
                               description: 'A Biobank resource definition for ERDERA FDPs, conforming to the Biobank schema',
                               prefix: 'biobank',
                               schemas: [uuids['Biobank']['uuid']],
                               targeturis: ['https://w3id.org/ejp-rd/vocabulary#Biobank'],
                               children: [distribution_child(resources)])

  puts "\nPatient Biobank Payload:"
  puts JSON.pretty_generate(resource.to_api_payload)

  resource.write_to_fdp(client: fdp)
rescue StandardError
  warn 'ignoring error'
end

# 9  Create a Guideline Resource
# Resource Includes :name, :uuid, :schemas, :description, :prefix, :targeturis, :children, :external_links
# Child:  :resourceDefinitionUuid, :relationUri, :listViewTitle, :listViewTagsUri, :listViewMetadata
# External Link:  :url, :label, :description
begin
  resource = FDP::Resource.new(client: fdp,
                               name: 'ERDERA Guideline',
                               description: 'A Guideline resource definition for ERDERA FDPs, conforming to the Guideline schema',
                               prefix: 'guideline',
                               schemas: [uuids['Guideline']['uuid']],
                               targeturis: ['https://w3id.org/ejp-rd/vocabulary#Guideline'])

  puts "\nPatient Guideline Payload:"
  puts JSON.pretty_generate(resource.to_api_payload)

  resource.write_to_fdp(client: fdp)
rescue StandardError
  warn 'ignoring error'
end

# 10  Create the first DataService Resource
# Resource Includes :name, :uuid, :schemas, :description, :prefix, :targeturis, :children, :external_links
# Child:  :resourceDefinitionUuid, :relationUri, :listViewTitle, :listViewTagsUri, :listViewMetadata
# External Link:  :url, :label, :description
begin
  resource = FDP::Resource.new(client: fdp,
                               name: 'ERDERA Top Level Data Service',
                               description: 'A top level data service resource definition for ERDERA FDPs. This is used for services that provide analytics, but not serving e.g. registry or biobank dasta',
                               prefix: 'dataservice1',
                               schemas: [uuids['Data Service']['uuid']],
                               targeturis: ['https://w3id.org/ejp-rd/vocabulary#DataService'],
                               external_links: [FDP::ResourceExternalLink.new(
                                 propertyuri: 'http://www.w3.org/ns/dcat#endpointURL',
                                 title: 'endpointURL'
                               ), FDP::ResourceExternalLink.new(
                                 propertyuri: 'http://www.w3.org/ns/dcat#endpointDescription',
                                 title: 'endpointDescription'
                               ), FDP::ResourceExternalLink.new(
                                 propertyuri: 'http://www.w3.org/ns/dcat#landingPage',
                                 title: 'landingPage'
                               )])

  puts "\nTop Level Data Service Payload:"
  puts JSON.pretty_generate(resource.to_api_payload)

  resource.write_to_fdp(client: fdp)
rescue StandardError
  warn 'ignoring error'
end

# 10  Create the second DataService Resource
# Resource Includes :name, :uuid, :schemas, :description, :prefix, :targeturis, :children, :external_links
# Child:  :resourceDefinitionUuid, :relationUri, :listViewTitle, :listViewTagsUri, :listViewMetadata
# External Link:  :title, :propertyuri
begin
  resource = FDP::Resource.new(client: fdp,
                               name: 'ERDERA Dataset Data Service',
                               description: 'A data service resource definition for ERDERA FDPs. This is used for services that serve datasets, e.g. registry or biobank data',
                               prefix: 'dataservice2',
                               schemas: [uuids['Data Service']['uuid']],
                               targeturis: ['https://w3id.org/ejp-rd/vocabulary#DataService'],
                               external_links: [FDP::ResourceExternalLink.new(
                                 propertyuri: 'http://www.w3.org/ns/dcat#endpointURL',
                                 title: 'endpointURL'
                               ), FDP::ResourceExternalLink.new(
                                 propertyuri: 'http://www.w3.org/ns/dcat#endpointDescription',
                                 title: 'endpointDescription'
                               ), FDP::ResourceExternalLink.new(
                                 propertyuri: 'http://www.w3.org/ns/dcat#landingPage',
                                 title: 'landingPage'
                               )])

  puts "\nDataset Data Service Payload:"
  puts JSON.pretty_generate(resource.to_api_payload)

  resource.write_to_fdp(client: fdp)
rescue StandardError
  warn 'ignoring error'
end

# refresh
uuids = fdp.list_current_schemas
resources = fdp.retrieve_current_resources
schemaobjs = fdp.retrieve_current_schemas

#   Making Connections....

# Catalog gets four new children: Biobank, Patient Registry, Guideline, and the top-level Data Service.
catalog = resources.find { |r| r.name == 'Catalog' }
# :resourceDefinitionUuid, :relationUri, :listViewTitle, :listViewTagsUri, :listViewMetadata
#
# Biobanks and Patient Registries are dcat:Datasets (their schemas extend Dataset), so the Catalog links
# them with dcat:dataset, as DCAT / HealthDCAT-AP / Health-RI harvesters expect. (Before 2026-12-02 they
# were linked with dct:hasPart; existing FDPs still have those links.) Guideline is not a Dataset and
# keeps dct:hasPart.
#
# NOTE: several child entries here share a relation (dcat:dataset: stock Dataset, Biobank, Patient
# Registry). The stock FDP's Catalog delete follows children by relation only and then fails on a
# child it has already deleted, leaving the Catalog undeletable. That needs the FDP fix in the
# markwilkinson/FAIRDataPoint fork (GenericMetadataService.delete; upstream PR FAIRDataTeam/FAIRDataPoint#1084),
# in fairdatasystems/fdpserv2 images from 2026-12-02 on; see ERDERA_vs_HealthRI_report.md.
catalog.children <<
  FDP::ResourceChild.new(
    resourceDefinitionUuid: resources.find { |r| r.name == 'ERDERA Biobank' }.uuid,
    relationUri: 'http://www.w3.org/ns/dcat#dataset',
    listViewTitle: 'ERDERA Biobanks',
    listViewTagsUri: 'http://www.w3.org/ns/dcat#theme'
  )
catalog.children <<
  FDP::ResourceChild.new(
    resourceDefinitionUuid: resources.find { |r| r.name == 'ERDERA Guideline' }.uuid,
    relationUri: 'http://purl.org/dc/terms/hasPart',
    listViewTitle: 'ERDERA Guidelines',
    listViewTagsUri: 'http://www.w3.org/ns/dcat#theme'
  )
catalog.children <<
  FDP::ResourceChild.new(
    resourceDefinitionUuid: resources.find { |r| r.name == 'ERDERA Patient Registry' }.uuid,
    relationUri: 'http://www.w3.org/ns/dcat#dataset',
    listViewTitle: 'ERDERA Patient Registries',
    listViewTagsUri: 'http://www.w3.org/ns/dcat#theme'
  )
catalog.children <<
  FDP::ResourceChild.new(
    resourceDefinitionUuid: resources.find { |r| r.name == 'ERDERA Top Level Data Service' }.uuid,
    relationUri: 'http://www.w3.org/ns/dcat#service', #  ATTENTION!!  THIS IS DEFINED BY DCAT3
    listViewTitle: 'Top Level Data Services',
    listViewTagsUri: 'http://www.w3.org/ns/dcat#theme'
  )

puts "\New Catalog Resource Payload:"
puts JSON.pretty_generate(catalog.to_api_payload)

catalog.write_to_fdp(client: fdp)

# Distribution has a DataService
distribution = resources.find { |r| r.name == 'Distribution' }
# add the new child - ERDERA Dataset Data Service
# :resourceDefinitionUuid, :relationUri, :listViewTitle, :listViewTagsUri, :listViewMetadata
distribution.children <<
  FDP::ResourceChild.new(
    resourceDefinitionUuid: resources.find { |r| r.name == 'ERDERA Dataset Data Service' }.uuid,
    relationUri: 'http://www.w3.org/ns/dcat#accessService', #  ATTENTION!!  THIS IS DEFINED BY DCAT3, and is DIFFErenT from above!!
    listViewTitle: 'Data Access Services',
    listViewTagsUri: 'http://www.w3.org/ns/dcat#theme'
  )

puts "\New Distribution Resource Payload:"
puts JSON.pretty_generate(distribution.to_api_payload)

distribution.write_to_fdp(client: fdp)

# Break the connection between the FDP and Data Service.
# Stock FDP: the FAIR Data Point schema extends Metadata Service, which extends Data Service, which
# extends Resource, so the FDP types its own root record dcat:DataService and dcat:Resource, which
# confuses harvesters and the Virtual Platform. (Until 2026-12-17 this script tried to fix it by
# listing Metadata Service and FAIR Data Point as the root's schemas, which changed nothing, because
# Metadata Service still extended Data Service.) Now Metadata Service extends nothing and carries
# the root's own fields (Schemas/metadata-service.shacl).
metadata_service = schemaobjs.find { |s| s.name == 'Metadata Service' } || abort("Schema 'Metadata Service' not found")
metadata_service.definition = File.read("#{schema_base}/metadata-service.shacl")
metadata_service.description = 'The FAIR Data Point itself (Sextans; not a dcat:DataService)'
metadata_service.parents = []
metadata_service.write_to_fdp(client: fdp) || abort("Writing schema 'Metadata Service' failed (see above)")

# The root record keeps the types it was given at install time until it is saved again, and the FDP
# recomputes them from the schemas on every save. So save it again, minus the old types: the FDP
# checks a record against every published shape whose target class the record mentions, so a root
# still saying "dcat:DataService" would fail the ERDERA Data Service shape. Its publisher's
# foaf:Agent type goes too, so that later edits are not held to other schemas' Agent shapes.
dcat = 'http://www.w3.org/ns/dcat#'
fdpo = 'https://w3id.org/fdp/fdp-o#'
old_root_types = ["#{dcat}DataService", "#{dcat}Resource", 'http://xmlns.com/foaf/0.1/Agent']
jsonld_headers = { Authorization: "Bearer #{fdp.token}", accept: 'application/ld+json',
                   content_type: 'application/ld+json' }
root_graph = JSON.parse(RestClient.get("#{base_url}/", jsonld_headers).body)
Array(root_graph.is_a?(Hash) ? root_graph['@graph'] || [root_graph] : root_graph).each do |node|
  next unless node['@type']

  node['@type'] = Array(node['@type']) - old_root_types
  node.delete('@type') if node['@type'].empty?
end
begin
  RestClient.put("#{base_url}/", root_graph.to_json, jsonld_headers)
rescue RestClient::ExceptionWithResponse => e
  abort "Re-saving the FDP root record failed (HTTP #{e.response.code}): #{e.response.body}"
end

graph = JSON.parse(RestClient.get("#{base_url}/", accept: 'application/ld+json').body)
graph = graph['@graph'] if graph.is_a?(Hash) && graph['@graph']
root = Array(graph).find { |n| Array(n['@type']).include?("#{fdpo}FAIRDataPoint") } || {}
puts "\nFDP root record #{root['@id']} is now typed:"
Array(root['@type']).each { |t| puts "  #{t}" }
abort 'The root is still typed dcat:DataService: please report this.' if Array(root['@type']).include?("#{dcat}DataService")
