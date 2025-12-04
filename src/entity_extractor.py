import json
import re
from typing import List, Dict, Any
from openai import OpenAI
from config import OPENAI_API_KEY, OPENAI_MODEL

class EntityExtractor:

    def __init__(self):
        
        try:
            self.client = OpenAI(api_key=OPENAI_API_KEY)
        except Exception as e:
            raise Exception(f"Failed to initialize OpenAI client: {e}")
    
    def extract_entities_and_relationships(self, text: str, document_id: str) -> Dict[str, Any]:
        """Extract entities, relationships, and numerical facts from text"""

        prompt = f"""Extract entities, relationships, and numerical facts from the following text.
Return a JSON object with:
- "entities": list of entities with type (PERSON, ORGANIZATION, POLICY, EXPENSE_TYPE, BENEFIT_TYPE, etc.)
- "relationships": list of relationships between entities (HAS_POLICY, REQUIRES, ALLOWS, CONTRADICTS, etc.)
- "facts": list of numerical facts with entity, attribute, value, and unit

Text:
{text[:3000]}

Return only valid JSON."""

        try:
            response = self.client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": "You are an expert at extracting structured information from legal and financial documents. Return only valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)
            return self._validate_extraction(result, document_id)
        except Exception as e:
            raise Exception(f"LLM extraction failed: {e}")

    def _validate_extraction(self, result: Dict[str, Any], document_id: str) -> Dict[str, Any]:
        """Validate and clean the extraction"""

        validated = {
            "entities": [],
            "relationships": [],
            "facts": []
        }

        if "entities" in result:
            for entity in result["entities"]:
                if isinstance(entity, dict) and "name" in entity:
                    validated["entities"].append({
                        "name": str(entity["name"]),
                        "type": entity.get("type", "UNKNOWN"),
                        "document_id": document_id
                    })

        if "relationships" in result:
            for rel in result["relationships"]:
                if isinstance(rel, dict) and "source" in rel and "target" in rel:
                    validated["relationships"].append({
                        "source": str(rel["source"]),
                        "target": str(rel["target"]),
                        "type": rel.get("type", "RELATED_TO"),
                        "document_id": document_id
                    })
        
        if "facts" in result:
            for fact in result["facts"]:
                if isinstance(fact, dict) and "entity" in fact and "attribute" in fact:
                    validated["facts"].append({
                        "entity": str(fact["entity"]),
                        "attribute": str(fact["attribute"]),
                        "value": str(fact.get("value", "")),
                        "unit": fact.get("unit", ""),
                        "document_id": document_id,
                        "context": fact.get("context", "")
                    })
        
        return validated