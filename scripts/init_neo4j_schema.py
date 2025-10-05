"""Initialize Neo4j schema with constraints and indexes."""

from neo4j import GraphDatabase
import sys
sys.path.append('.')
from src.shared.config import settings
from src.shared.observability import logger


def init_schema():
    """Create constraints and indexes in Neo4j."""
    logger.info("initializing_neo4j_schema", uri=settings.neo4j_uri)

    driver = GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password)
    )

    try:
        with driver.session() as session:
            # Create constraints
            constraints = [
                "CREATE CONSTRAINT person_id IF NOT EXISTS FOR (p:Person) REQUIRE p.id IS UNIQUE",
                "CREATE CONSTRAINT topic_name IF NOT EXISTS FOR (t:Topic) REQUIRE t.name IS UNIQUE",
                "CREATE CONSTRAINT product_id IF NOT EXISTS FOR (p:Product) REQUIRE p.id IS UNIQUE",
                "CREATE CONSTRAINT event_id IF NOT EXISTS FOR (e:Event) REQUIRE e.id IS UNIQUE",
                "CREATE CONSTRAINT doc_id IF NOT EXISTS FOR (d:Document) REQUIRE d.id IS UNIQUE",
                "CREATE CONSTRAINT project_name IF NOT EXISTS FOR (p:Project) REQUIRE p.name IS UNIQUE",
                "CREATE CONSTRAINT experience_desc IF NOT EXISTS FOR (e:Experience) REQUIRE e.description IS UNIQUE",
                "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (e:Entity) REQUIRE e.id IS UNIQUE",
            ]

            for constraint in constraints:
                try:
                    session.run(constraint)
                    logger.info("constraint_created", constraint=constraint)
                except Exception as e:
                    logger.warning("constraint_creation_skipped", constraint=constraint, reason=str(e))

            # Create indexes for performance
            indexes = [
                "CREATE INDEX person_name IF NOT EXISTS FOR (p:Person) ON (p.name)",
                "CREATE INDEX topic_name_idx IF NOT EXISTS FOR (t:Topic) ON (t.name)",
            ]

            for index in indexes:
                try:
                    session.run(index)
                    logger.info("index_created", index=index)
                except Exception as e:
                    logger.warning("index_creation_skipped", index=index, reason=str(e))

        logger.info("neo4j_schema_initialized")

    except Exception as e:
        logger.error("schema_initialization_failed", error=str(e))
        raise
    finally:
        driver.close()


if __name__ == "__main__":
    init_schema()
