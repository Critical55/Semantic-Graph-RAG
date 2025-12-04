from typing import Dict, Any
from enum import Enum


class Severity(str, Enum):

    VIOLATION = "Violation"
    WARNING = "Warning"
    INFO = "Info"


class SHACLConstraint:
    """SHACL constraint definitions for logical rules"""
    
    @staticmethod
    def get_uniqueness_constraint() -> Dict[str, Any]:
        """Constraint: Each entity should have unique facts per attribute per document
        
        SHACL Uniqueness Constraint (sh:unique)
        Ensures no duplicate facts for the same entity-attribute-document combination.
        """

        return {
            "name": "UniqueFactPerDocument",
            "description": "Each entity-attribute-document combination should have at most one fact",
            "severity": Severity.VIOLATION,
            "type": "uniqueness"
        }
    
    @staticmethod
    def get_consistency_constraint() -> Dict[str, Any]:
        """Constraint: Facts about same entity-attribute should be consistent
        
        SHACL Consistency Constraint (logical rule)
        Ensures facts about the same entity-attribute have consistent values across documents.
        """
        
        return {
            "name": "FactConsistency",
            "description": "Facts about the same entity-attribute should have consistent values",
            "severity": Severity.VIOLATION,
            "type": "consistency"
        }
