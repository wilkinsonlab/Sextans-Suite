# frozen_string_literal: true

require 'set'

# Gives every graph-less line of an N-Quads document a named graph.
#
# The CARE-SM-2 YARRRML mapping emits some triples with no graph (each
# Record's rdfs:label and identifier, date labels, ...: 26 of the 78 lines
# per CSV row as of 2026-12-16). Virtuoso's Graph Store Protocol endpoint
# ignores the upload's ?graph= target for these and files them under a graph
# it calls `urn:dummy`, which the daemon never cleared, so they piled up run
# after run. Giving them the install's own graph (TRIPLESTORE_GRAPH) lets
# clear_all_graphs replace them on every load like the record graphs.
#
# A line is graph-less when it has three RDF terms instead of four. That can't
# be told from the line ending alone (`<s> <p> <o> .` ends in `> .` just like a
# quad), so the terms are actually tokenized.
module NQuadsGraph
  TERM = /\G[ \t]*(<[^>]*>|_:[^ \t]+|"(?:[^"\\]|\\.)*"(?:@[A-Za-z][A-Za-z0-9-]*|\^\^<[^>]*>)?)/
  STATEMENT_END = /\G[ \t]*\.[ \t]*\z/

  # Returns [new_text, lines_given_a_graph, lines_left_unparsed].
  def self.assign_default_graph(text, graph_iri)
    raise ArgumentError, "invalid graph IRI: #{graph_iri.inspect}" if graph_iri.to_s.empty? || graph_iri =~ /[<>\s"]/

    added = 0
    unparsed = 0
    out = +''
    text.each_line do |raw|
      line = raw.chomp
      if line.strip.empty? || line.lstrip.start_with?('#')
        out << raw
        next
      end
      terms, end_pos = count_terms(line)
      if terms == 3
        out << line[0...end_pos] << " <#{graph_iri}> .\n"
        added += 1
      else
        unparsed += 1 if terms.nil?
        out << raw
      end
    end
    [out, added, unparsed]
  end

  # The set of named graphs used in an N-Quads document.
  def self.graphs(text)
    found = Set.new
    text.each_line do |raw|
      line = raw.chomp
      terms, end_pos = count_terms(line)
      next unless terms == 4

      found << line[0...end_pos][/<([^>]*)>\z/, 1]
    end
    found
  end

  def self.blank_nodes?(text)
    text.match?(/(?:\A|[ \t\n])_:/)
  end

  # Number of terms on a statement line and the offset just after the last
  # one, or nil if the line is not a well-formed 3- or 4-term statement.
  def self.count_terms(line)
    pos = 0
    terms = 0
    while (m = TERM.match(line, pos))
      terms += 1
      pos = m.end(0)
    end
    return nil unless STATEMENT_END.match(line, pos) && [3, 4].include?(terms)

    [terms, pos]
  end
end
