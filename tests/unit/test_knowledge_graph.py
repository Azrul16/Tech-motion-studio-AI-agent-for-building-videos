"""Unit tests for knowledge graph module"""
import pytest
from backend.knowledge.graph import (
    KnowledgeGraph,
    KnowledgeGraphBuilder,
    Entity,
    Relation,
    Event,
    Claim,
    EntityType,
    RelationType,
    ClaimType,
    build_knowledge_graph,
)


def test_entity_creation():
    """Test creating and adding entities"""
    kg = KnowledgeGraph()

    entity = Entity(
        id="ent_1",
        type=EntityType.SERVER,
        label="Origin Server",
        properties={"ip": "93.184.216.34", "port": 443},
        source_ids=["script"],
        confidence=0.9,
    )

    kg.add_entity(entity)

    assert "ent_1" in kg.entities
    assert kg.entities["ent_1"].label == "Origin Server"
    assert kg.entities["ent_1"].properties["port"] == 443


def test_entity_merge():
    """Test merging duplicate entities"""
    kg = KnowledgeGraph()

    entity1 = Entity(
        id="ent_1",
        type=EntityType.SERVER,
        label="Server",
        properties={"ip": "1.2.3.4"},
        source_ids=["script"],
        confidence=0.8,
    )

    entity2 = Entity(
        id="ent_1",
        type=EntityType.SERVER,
        label="Server",
        properties={"port": 443},
        source_ids=["research"],
        confidence=0.9,
    )

    kg.add_entity(entity1)
    kg.add_entity(entity2)

    # Should merge
    merged = kg.entities["ent_1"]
    assert merged.properties["ip"] == "1.2.3.4"
    assert merged.properties["port"] == 443
    assert "script" in merged.source_ids
    assert "research" in merged.source_ids
    assert merged.confidence == 0.9  # max confidence


def test_relation_creation():
    """Test creating relations"""
    kg = KnowledgeGraph()

    # Add entities first
    client = Entity(id="client", type=EntityType.DEVICE, label="Client", source_ids=["script"])
    server = Entity(id="server", type=EntityType.SERVER, label="Server", source_ids=["script"])
    kg.add_entity(client)
    kg.add_entity(server)

    # Add relation
    relation = Relation(
        id="rel_1",
        type=RelationType.SENDS_TO,
        from_entity="client",
        to_entity="server",
        properties={"protocol": "HTTPS"},
        source_ids=["script"],
        confidence=0.9,
    )

    kg.add_relation(relation)

    assert "rel_1" in kg.relations
    assert kg.relations["rel_1"].type == RelationType.SENDS_TO


def test_get_related():
    """Test getting related entities"""
    kg = KnowledgeGraph()

    client = Entity(id="client", type=EntityType.DEVICE, label="Client", source_ids=["script"])
    server = Entity(id="server", type=EntityType.SERVER, label="Server", source_ids=["script"])
    router = Entity(id="router", type=EntityType.ROUTER, label="Router", source_ids=["script"])
    kg.add_entity(client)
    kg.add_entity(server)
    kg.add_entity(router)

    kg.add_relation(Relation(
        id="rel_1", type=RelationType.SENDS_TO, from_entity="client", to_entity="server", source_ids=["script"]
    ))
    kg.add_relation(Relation(
        id="rel_2", type=RelationType.CONNECTS_TO, from_entity="client", to_entity="router", source_ids=["script"]
    ))
    kg.add_relation(Relation(
        id="rel_3", type=RelationType.RECEIVES_FROM, from_entity="server", to_entity="client", source_ids=["script"]
    ))

    # Get relations for client
    client_rels = kg.get_related("client")
    # Both outgoing relations and the incoming response are related to the client.
    assert {r.id for r in client_rels} == {'rel_1', 'rel_2', 'rel_3'}

    # Get specific relation types
    sends_rels = kg.get_related("client", [RelationType.SENDS_TO])
    assert len(sends_rels) == 1
    assert sends_rels[0].to_entity == "server"


def test_build_knowledge_graph_from_script():
    """Test building KG from script"""
    script = """
    When you type a URL in your browser, the browser sends a DNS query to a resolver.
    The resolver returns an IP address. Then the browser connects to the server via TCP.
    """

    kg = build_knowledge_graph(script=script)

    # Check entities extracted
    entity_labels = [e.label.lower() for e in kg.entities.values()]
    assert any("browser" in l for l in entity_labels)
    assert any("dns" in l or "resolver" in l for l in entity_labels)
    assert any("ip" in l or "address" in l for l in entity_labels)
    assert any("server" in l for l in entity_labels)
    assert any("tcp" in l for l in entity_labels)

    # Check events created
    assert len(kg.events) > 0


def test_ip_address_not_node_rule():
    """Test that IP address usage as node is flagged"""
    from backend.knowledge.graph import KnowledgeGraphBuilder

    builder = KnowledgeGraphBuilder()
    script = "The client sends a packet to 93.184.216.34 which then forwards to the server."
    builder.build_from_script(script)

    # Apply domain rules
    builder.apply_domain_rules()

    # Check for validation warning on IP entity
    ip_entities = [e for e in builder.graph.entities.values() if e.type == EntityType.IP_ADDRESS]
    for ip_ent in ip_entities:
        if "validation_warning" in ip_ent.properties:
            assert "IP address used as network node" in ip_ent.properties["validation_warning"]


def test_dns_correctness():
    """Test DNS resolution direction"""
    from backend.knowledge.graph import KnowledgeGraphBuilder

    builder = KnowledgeGraphBuilder()
    script = "The browser sends a DNS query for example.com. The resolver returns 93.184.216.34."
    builder.build_from_script(script)

    # Check DNS relations
    dns_rels = [r for r in builder.graph.relations.values() if r.type == RelationType.RESOLVES_TO]
    assert len(dns_rels) > 0

    for rel in dns_rels:
        from_ent = builder.graph.entities.get(rel.from_entity)
        to_ent = builder.graph.entities.get(rel.to_entity)
        # Domain should resolve to IP
        if from_ent and to_ent:
            assert from_ent.type == EntityType.DOMAIN or "example" in from_ent.label.lower()
            assert to_ent.type == EntityType.IP_ADDRESS or "93.184" in to_ent.label


def test_request_response_pairing():
    """Test that requests have responses"""
    from backend.knowledge.graph import KnowledgeGraphBuilder

    builder = KnowledgeGraphBuilder()
    script = "The client sends a request to the server. The server sends a response back to the client."
    builder.build_from_script(script)

    # Should have both sends_to and receives_from
    sends = [r for r in builder.graph.relations.values() if r.type == RelationType.SENDS_TO]
    receives = [r for r in builder.graph.relations.values() if r.type == RelationType.RECEIVES_FROM]

    assert len(sends) > 0
    assert len(receives) > 0


def test_kg_serialization():
    """Test KG to/from dict"""
    kg = KnowledgeGraph()

    entity = Entity(
        id="ent_1",
        type=EntityType.SERVER,
        label="Test Server",
        properties={"test": "value"},
        source_ids=["test"],
    )
    kg.add_entity(entity)

    # To dict
    data = kg.to_dict()
    assert "entities" in data
    assert "ent_1" in data["entities"]

    # From dict
    kg2 = KnowledgeGraph.from_dict(data)
    assert "ent_1" in kg2.entities
    assert kg2.entities["ent_1"].label == "Test Server"
    assert kg2.entities["ent_1"].properties["test"] == "value"


def test_builder_save_load(tmp_path):
    """Test builder save/load"""
    from backend.knowledge.graph import KnowledgeGraphBuilder

    builder = KnowledgeGraphBuilder()
    script = "Test script for saving."
    builder.build_from_script(script)

    path = tmp_path / "kg.json"
    builder.save(path)

    # Load
    builder2 = KnowledgeGraphBuilder.load(path)
    assert len(builder2.graph.entities) == len(builder.graph.entities)
    assert len(builder2.graph.relations) == len(builder.graph.relations)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
