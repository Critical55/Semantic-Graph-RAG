from typing import List, Dict, Any
from neo4j import GraphDatabase
from config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD

class GraphStore:

    def __init__(self):
        self.driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        self._create_constraints()

    def close(self):
        """Close the database connection"""

        self.driver.close()

    def _create_constraints(self):
        """Create unique constraints for entities"""

        with self.driver.session() as session:
            session.run("""
                CREATE CONSTRAINT entity_name IF NOT EXISTS
                FOR (e:Entity) REQUIRE e.name IS UNIQUE
            """)
            
            session.run("""
                CREATE CONSTRAINT document_id IF NOT EXISTS
                FOR (d:Document) REQUIRE d.id IS UNIQUE
            """)

    def add_document(self, document_id: str, filename: str, title: str):
        """Add a document node"""

        with self.driver.session() as session:
            session.run("""
                MERGE (d:Document {id: $document_id})
                SET d.filename = $filename,
                    d.title = $title
            """, document_id=document_id, filename=filename, title=title)
    
    def add_entities(self, entities: List[Dict[str, Any]]):
        """Add entity nodes"""

        with self.driver.session() as session:
            for entity in entities:
                session.run("""
                    MERGE (e:Entity {name: $name})
                    SET e.type = $type,
                        e.document_id = $document_id
                    WITH e
                    MATCH (d:Document {id: $document_id})
                    MERGE (d)-[:CONTAINS]->(e)
                """, name=entity["name"], type=entity["type"], 
                     document_id=entity["document_id"])
    
    def add_relationships(self, relationships: List[Dict[str, Any]]):
        """Add relationship edges"""

        with self.driver.session() as session:
            for rel in relationships:
                rel_type = rel.get("type", "RELATES_TO")
                rel_type_clean = rel_type.replace(" ", "_").upper()
                
                query = f"""
                    MATCH (source:Entity {{name: $source}})
                    MATCH (target:Entity {{name: $target}})
                    MERGE (source)-[r:{rel_type_clean}]->(target)
                    SET r.document_id = $document_id,
                        r.type = $rel_type
                """
                session.run(query, source=rel["source"], target=rel["target"],
                          rel_type=rel_type, document_id=rel["document_id"])
    
    def add_facts(self, facts: List[Dict[str, Any]]):
        """Add numerical facts as Fact nodes connected to entities"""

        with self.driver.session() as session:
            for fact in facts:
                entity = str(fact.get("entity", ""))
                attribute = str(fact.get("attribute", ""))
                value = str(fact.get("value", ""))
                unit = str(fact.get("unit") or "")
                document_id = str(fact.get("document_id", ""))
                
                if not entity or not attribute or not value or not document_id:
                    continue
                
                session.run("""
                    MERGE (e:Entity {name: $entity})
                    MERGE (f:Fact {
                        entity: $entity,
                        attribute: $attribute,
                        value: $value,
                        document_id: $document_id
                    })
                    SET f.unit = $unit
                    MERGE (e)-[:HAS_FACT]->(f)
                    WITH f
                    MATCH (d:Document {id: $document_id})
                    MERGE (d)-[:CONTAINS_FACT]->(f)
                """, entity=entity, attribute=attribute,
                     value=value, unit=unit, document_id=document_id)
    
    def search_entities(self, entity_name: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Search for entities by name"""
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (e:Entity)
                WHERE e.name CONTAINS $name
                OPTIONAL MATCH (e)-[r:RELATES_TO]->(related:Entity)
                RETURN e, collect(DISTINCT related) as related_entities
                LIMIT $top_k
            """, name=entity_name, top_k=top_k)
            
            entities = []
            for record in result:
                entity = dict(record["e"])
                entities.append({
                    "name": entity.get("name"),
                    "type": entity.get("type"),
                    "related": [dict(e) for e in record["related_entities"]]
                })
            
            return entities
    
    def get_entity_facts(self, entity_name: str) -> Dict[str, Any]:
        """Get all facts about an entity"""

        with self.driver.session() as session:
            result = session.run("""
                MATCH (e:Entity {name: $name})-[:HAS_FACT]->(f:Fact)
                RETURN f.attribute as attribute, f.value as value, f.unit as unit, f.document_id as document_id
            """, name=entity_name)
            
            facts = {}
            for record in result:
                attr = record["attribute"]
                if attr not in facts:
                    facts[attr] = []
                facts[attr].append({
                    "value": record["value"],
                    "unit": record["unit"],
                    "document_id": record["document_id"]
                })
            
            return facts
    
    def find_contradictions(self, entity_name: str, attribute: str) -> List[Dict[str, Any]]:
        """Find contradictory facts about an entity attribute"""

        with self.driver.session() as session:
            result = session.run("""
                MATCH (e:Entity {name: $name})-[:HAS_FACT]->(f:Fact)
                WHERE f.attribute = $attribute
                MATCH (d:Document {id: f.document_id})
                RETURN f.value as value,
                       f.unit as unit,
                       d.id as document_id,
                       d.filename as filename
            """, name=entity_name, attribute=attribute)
            
            facts = []
            for record in result:
                facts.append({
                    "value": record["value"],
                    "unit": record["unit"],
                    "document_id": record["document_id"],
                    "filename": record["filename"]
                })
            
            contradictions = []
            seen_values = {}
            for fact in facts:
                value_key = f"{fact['value']}_{fact['unit']}"
                if value_key in seen_values:
                    contradictions.append({
                        "entity": entity_name,
                        "attribute": attribute,
                        "value1": seen_values[value_key],
                        "value2": fact,
                        "type": "CONTRADICTION"
                    })
                else:
                    for seen_key, seen_fact in seen_values.items():
                        if seen_fact['unit'] == fact['unit'] and seen_fact['value'] != fact['value']:
                            contradictions.append({
                                "entity": entity_name,
                                "attribute": attribute,
                                "value1": seen_fact,
                                "value2": fact,
                                "type": "CONTRADICTION"
                            })
                            break
                    seen_values[value_key] = fact
            
            return contradictions
    
    def get_related_documents(self, entity_name: str) -> List[str]:
        """Get all documents mentioning an entity"""

        with self.driver.session() as session:
            result = session.run("""
                MATCH (e:Entity {name: $name})
                MATCH (d:Document)-[:CONTAINS]->(e)
                RETURN DISTINCT d.id as document_id
            """, name=entity_name)
            
            return [record["document_id"] for record in result]

    def expand_graph_neighbors(self, document_id: str, max_hops: int = 2) -> Dict[str, Any]:
        """Expand graph neighbors for a document (multi-hop traversal)"""
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (d:Document {id: $doc_id})-[:CONTAINS]->(e:Entity)
                RETURN e.name as entity_name, e.type as entity_type, 1 as hop_distance
            """, doc_id=document_id)
            
            entities_1hop = []
            entity_names_1hop = set()
            for record in result:
                entity_name = record["entity_name"]
                entities_1hop.append({
                    "name": entity_name,
                    "type": record["entity_type"],
                    "hop_distance": 1
                })
                entity_names_1hop.add(entity_name)
            
            entities_2hop = []
            if max_hops >= 2:
                for entity_name in entity_names_1hop:
                    result = session.run("""
                        MATCH (e1:Entity {name: $name})-[r]->(e2:Entity)
                        WHERE NOT e2.name IN $existing
                        RETURN DISTINCT e2.name as entity_name, e2.type as entity_type
                    """, name=entity_name, existing=list(entity_names_1hop))
                    
                    for record in result:
                        entities_2hop.append({
                            "name": record["entity_name"],
                            "type": record["entity_type"],
                            "hop_distance": 2
                        })
            
            all_entity_names = entity_names_1hop | {e["name"] for e in entities_2hop}
            facts = {}
            related_docs = set()
            
            for entity_name in all_entity_names:
                entity_facts = self.get_entity_facts(entity_name)
                facts[entity_name] = entity_facts
                
                docs = self.get_related_documents(entity_name)
                related_docs.update(docs)
            
            hop_distances = {}
            for entity in entities_1hop + entities_2hop:
                hop_distances[entity["name"]] = entity["hop_distance"]
            
            return {
                "entities": entities_1hop + entities_2hop,
                "facts": facts,
                "related_documents": list(related_docs),
                "hop_distances": hop_distances
            }
    
    def get_entity_connections(self, entity_name: str, max_hops: int = 2) -> Dict[str, Any]:
        """Get entity connections with hop distances"""

        with self.driver.session() as session:
            result_1hop = session.run("""
                MATCH (e:Entity {name: $name})-[r]->(related:Entity)
                RETURN DISTINCT related.name as name, related.type as type
            """, name=entity_name)
            
            direct_connections = []
            direct_names = set()
            for record in result_1hop:
                name = record["name"]
                direct_connections.append({
                    "name": name,
                    "type": record["type"]
                })
                direct_names.add(name)
            
            indirect_connections = []
            if max_hops >= 2 and direct_names:
                result_2hop = session.run("""
                    MATCH (e1:Entity {name: $source})-[r1]->(e2:Entity)-[r2]->(e3:Entity)
                    WHERE NOT e3.name = $source AND NOT e3.name IN $directs
                    RETURN DISTINCT e3.name as name, e3.type as type
                """, source=entity_name, directs=list(direct_names))
                
                for record in result_2hop:
                    indirect_connections.append({
                        "name": record["name"],
                        "type": record["type"]
                    })
            
            hop_distances = {}
            for conn in direct_connections:
                hop_distances[conn["name"]] = 1
            for conn in indirect_connections:
                if conn["name"] not in hop_distances:
                    hop_distances[conn["name"]] = 2
            
            return {
                "direct_connections": direct_connections,
                "indirect_connections": indirect_connections,
                "connection_count": len(direct_connections) + len(indirect_connections),
                "hop_distances": hop_distances
            }