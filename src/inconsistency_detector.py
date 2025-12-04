from typing import List, Dict, Any

from graph_store import GraphStore
from vector_store import VectorStore
from shacl_shapes import SHACLConstraint


class InconsistencyDetector:
    """Detect inconsistencies using SHACL validation (industry standard)"""
    
    def __init__(self, graph_store: GraphStore, vector_store: VectorStore):
        self.graph_store = graph_store
        self.vector_store = vector_store
    
    def detect_all_inconsistencies(self) -> List[Dict[str, Any]]:
        """Detect all inconsistencies using SHACL validation
        
        Implements only:
        - SHACL_UNIQUENESS_VIOLATION: Duplicate values
        - SHACL_CONSISTENCY_VIOLATION: Conflicting values
        """

        inconsistencies = []
        
        uniqueness_violations = self._validate_uniqueness_constraints()
        inconsistencies.extend(uniqueness_violations)
        
        consistency_violations = self._validate_consistency_constraints()
        inconsistencies.extend(consistency_violations)
        
        return inconsistencies
    
    
    def _validate_uniqueness_constraints(self) -> List[Dict[str, Any]]:
        """SHACL: Validate uniqueness constraints (sh:unique)"""
        violations = []
        constraint = SHACLConstraint.get_uniqueness_constraint()
        
        with self.graph_store.driver.session() as session:
            result = session.run("""
                MATCH (f:Fact)
                WITH f.entity as entity, f.attribute as attribute, f.document_id as doc_id, 
                     collect(f) as facts
                WHERE size(facts) > 1
                RETURN entity, attribute, doc_id, facts
            """)
            
            for record in result:
                entity = record["entity"]
                attribute = record["attribute"]
                doc_id = record["doc_id"]
                facts = record["facts"]
                
                violations.append({
                    "type": "SHACL_UNIQUENESS_VIOLATION",
                    "severity": constraint["severity"].value,
                    "constraint": constraint["name"],
                    "entity": entity,
                    "attribute": attribute,
                    "document_id": doc_id,
                    "duplicate_count": len(facts),
                    "message": f"Multiple facts found for entity '{entity}', attribute '{attribute}', document '{doc_id}'. Expected unique."
                })
        
        return violations
    
    
    def _validate_consistency_constraints(self) -> List[Dict[str, Any]]:
        """SHACL: Validate consistency constraints (logical rules)"""

        violations = []
        constraint = SHACLConstraint.get_consistency_constraint()
        
        entities = self._get_all_entities_with_facts()
        
        for entity in entities:
            entity_name = entity["name"]
            facts = self.graph_store.get_entity_facts(entity_name)
            
            for attribute, fact_list in facts.items():
                if isinstance(fact_list, list) and len(fact_list) > 1:
                    unique_values = {}
                    for fact in fact_list:
                        value_key = f"{fact['value']}_{fact['unit']}"
                        if value_key not in unique_values:
                            unique_values[value_key] = fact
                    
                    if len(unique_values) > 1:
                        values_list = list(unique_values.values())
                        value_strings = [f"{v['value']} {v['unit']}" for v in values_list]
                        
                        violations.append({
                            "type": "SHACL_CONSISTENCY_VIOLATION",
                            "severity": constraint["severity"].value,
                            "constraint": constraint["name"],
                            "entity": entity_name,
                            "attribute": attribute,
                            "conflicting_values": values_list,
                            "description": f"Entity '{entity_name}' has inconsistent values for '{attribute}': {', '.join(value_strings)}",
                            "documents": [v["document_id"] for v in values_list],
                            "message": f"Consistency violation: Multiple conflicting values for '{entity_name}.{attribute}'"
                        })
        
        return violations
    
    def _get_all_entities_with_facts(self) -> List[Dict[str, Any]]:
        """Get all entities that have fact attributes"""
        with self.graph_store.driver.session() as session:
            result = session.run("""
                MATCH (e:Entity)
                WHERE e.name IS NOT NULL
                RETURN DISTINCT e.name as name, e.type as type
            """)
            
            return [{"name": record["name"], "type": record["type"]} 
                   for record in result]
    
    
    def check_query_inconsistency(self, query: str) -> List[Dict[str, Any]]:
        """Check for inconsistencies related to a specific query using SHACL"""
        inconsistencies = []
        
        query_lower = query.lower()
        entity_keywords = ["pto", "expense", "travel", "policy", "reimbursement"]
        
        for keyword in entity_keywords:
            if keyword in query_lower:
                entities = self.graph_store.search_entities(keyword, top_k=5)
                for entity in entities:
                    entity_name = entity["name"]
                    
                    all_uniqueness = self._validate_uniqueness_constraints()
                    entity_uniqueness = [v for v in all_uniqueness 
                                       if v.get("entity") == entity_name]
                    inconsistencies.extend(entity_uniqueness)
                    
                    all_consistency = self._validate_consistency_constraints()
                    entity_consistency = [v for v in all_consistency 
                                        if v.get("entity") == entity_name]
                    inconsistencies.extend(entity_consistency)
        
        return inconsistencies
