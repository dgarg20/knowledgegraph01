"""Agent-KG: Knowledge Graph writer for Neo4j."""

from neo4j import GraphDatabase
from typing import List, Dict, Any
from src.shared.config import settings
from src.shared.observability import logger, db_query_duration


class KnowledgeGraphClient:
    """Neo4j Knowledge Graph client."""

    def __init__(self):
        self.driver = GraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password)
        )
        logger.info("neo4j_connected", uri=settings.neo4j_uri)

    def close(self):
        """Close driver connection."""
        self.driver.close()

    def upsert_fact(self, fact: Dict[str, Any]):
        """
        Insert or update a fact in the Knowledge Graph.

        Args:
            fact: Fact dictionary with s, p, o, confidence, ts, quote, source_video
        """
        with self.driver.session() as session:
            with db_query_duration.labels(database='neo4j', operation='upsert_fact').time():
                session.execute_write(self._create_fact, fact)

    @staticmethod
    def _create_fact(tx, fact: Dict[str, Any]):
        """Create nodes and relationship for a fact."""
        # Simple PREFERS relationship
        if fact['p'] == 'PREFERS':
            query = """
            MERGE (s:Person {id: $subject})
            ON CREATE SET s.name = $subject

            MERGE (o:Topic {name: $object})

            MERGE (s)-[r:PREFERS]->(o)
            SET r.confidence = $confidence,
                r.timestamp = $ts,
                r.quote = $quote,
                r.source_video = $source_video,
                r.updated_at = datetime()
            """
            tx.run(query,
                subject=fact['s'],
                object=fact['o'],
                confidence=fact['confidence'],
                ts=fact['ts'],
                quote=fact['quote'],
                source_video=fact['source_video']
            )

        elif fact['p'] == 'KNOWS_SKILL':
            query = """
            MERGE (s:Person {id: $subject})
            ON CREATE SET s.name = $subject

            MERGE (o:Topic {name: $object})

            MERGE (s)-[r:KNOWS_SKILL]->(o)
            SET r.confidence = $confidence,
                r.evidence_doc = $source_video,
                r.first_mentioned = $ts,
                r.quote = $quote,
                r.updated_at = datetime()
            """
            tx.run(query,
                subject=fact['s'],
                object=fact['o'],
                confidence=fact['confidence'],
                source_video=fact['source_video'],
                ts=fact['ts'],
                quote=fact.get('quote', '')
            )

        elif fact['p'] == 'WORKED_ON':
            query = """
            MERGE (s:Person {id: $subject})
            ON CREATE SET s.name = $subject

            MERGE (o:Project {name: $object})

            MERGE (s)-[r:WORKED_ON]->(o)
            SET r.confidence = $confidence,
                r.timestamp = $ts,
                r.quote = $quote,
                r.source_video = $source_video,
                r.updated_at = datetime()
            """
            tx.run(query,
                subject=fact['s'],
                object=fact['o'],
                confidence=fact['confidence'],
                ts=fact['ts'],
                quote=fact['quote'],
                source_video=fact['source_video']
            )

        elif fact['p'] == 'MENTIONED':
            query = """
            MERGE (s:Person {id: $subject})
            ON CREATE SET s.name = $subject

            MERGE (o:Topic {name: $object})

            MERGE (s)-[r:MENTIONED]->(o)
            SET r.confidence = $confidence,
                r.timestamp = $ts,
                r.quote = $quote,
                r.source_video = $source_video,
                r.updated_at = datetime()
            """
            tx.run(query,
                subject=fact['s'],
                object=fact['o'],
                confidence=fact['confidence'],
                ts=fact['ts'],
                quote=fact['quote'],
                source_video=fact['source_video']
            )

        elif fact['p'] == 'EXPERIENCED':
            query = """
            MERGE (s:Person {id: $subject})
            ON CREATE SET s.name = $subject

            MERGE (o:Experience {description: $object})

            MERGE (s)-[r:EXPERIENCED]->(o)
            SET r.confidence = $confidence,
                r.timestamp = $ts,
                r.quote = $quote,
                r.source_video = $source_video,
                r.updated_at = datetime()
            """
            tx.run(query,
                subject=fact['s'],
                object=fact['o'],
                confidence=fact['confidence'],
                ts=fact['ts'],
                quote=fact['quote'],
                source_video=fact['source_video']
            )

        else:
            # Generic relationship for unknown types
            logger.warning("unknown_relationship_type", predicate=fact['p'])
            query = """
            MERGE (s:Entity {id: $subject})
            ON CREATE SET s.name = $subject

            MERGE (o:Entity {id: $object})
            ON CREATE SET o.name = $object

            MERGE (s)-[r:RELATES_TO]->(o)
            SET r.original_predicate = $predicate,
                r.confidence = $confidence,
                r.timestamp = $ts,
                r.quote = $quote,
                r.source_video = $source_video,
                r.updated_at = datetime()
            """
            tx.run(query,
                subject=fact['s'],
                object=fact['o'],
                predicate=fact['p'],
                confidence=fact['confidence'],
                ts=fact['ts'],
                quote=fact.get('quote', ''),
                source_video=fact['source_video']
            )

    def batch_upsert_facts(self, facts: List[Dict[str, Any]]):
        """Batch insert facts."""
        with self.driver.session() as session:
            for fact in facts:
                try:
                    session.execute_write(self._create_fact, fact)
                except Exception as e:
                    logger.error("fact_upsert_failed", fact=fact, error=str(e))

    def query_facts(self, entities: List[str]) -> List[Dict[str, Any]]:
        """
        Query facts related to entities.

        Args:
            entities: List of entity names

        Returns:
            List of fact dictionaries
        """
        with self.driver.session() as session:
            with db_query_duration.labels(database='neo4j', operation='query_facts').time():
                query = """
                MATCH (s)-[r]->(o)
                WHERE s.name IN $entities OR o.name IN $entities
                RETURN s.name as subject,
                       type(r) as predicate,
                       o.name as object,
                       r.confidence as confidence,
                       r.quote as quote,
                       r.timestamp as ts,
                       r.source_video as source_video
                ORDER BY r.confidence DESC
                LIMIT 20
                """
                result = session.run(query, entities=entities)
                return [dict(record) for record in result]


# Global KG client instance
kg_client = None


def get_kg_client() -> KnowledgeGraphClient:
    """Get or create KG client."""
    global kg_client
    if kg_client is None:
        kg_client = KnowledgeGraphClient()
    return kg_client


async def write_facts_to_kg(payload: Dict[str, Any]):
    """
    Write facts to Knowledge Graph.

    Args:
        payload: Job payload with video_id, facts
    """
    video_id = payload['video_id']
    facts = payload['facts']

    logger.info("kg_write_started", video_id=video_id, fact_count=len(facts))

    try:
        client = get_kg_client()
        client.batch_upsert_facts(facts)

        logger.info("kg_write_completed", video_id=video_id, fact_count=len(facts))

    except Exception as e:
        logger.error("kg_write_failed", video_id=video_id, error=str(e))
        raise
