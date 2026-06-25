"""
Engine E1: NLP Skill Parser
----------------------------
Parses free-text pipeline demand descriptions (from SOWs / HubSpot) and maps
them to canonical SubSkill IDs from the skills taxonomy.

Approach:
  - Builds a keyword-to-skill index from the skills table at startup.
  - Uses TF-IDF + cosine similarity to rank the best matching skills.
  - Returns a ranked list of (skill_id, canonical_name, similarity_score).

This avoids requiring external LLM APIs while still providing intelligent
free-text matching with synonym awareness.
"""
import re
import json
from typing import List, Dict, Tuple
from collections import defaultdict

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session

from app.models import Skill, PipelineDemand


# ---------------------------------------------------------------------------
# Skill adjacency / synonym map – manual enrichment for better matching
# ---------------------------------------------------------------------------
SYNONYM_MAP = {
    "pyspark": ["spark", "apache spark", "pyspark"],
    "spark sql": ["spark", "sparksql", "spark-sql"],
    "snowflake": ["snowflake", "snowflake db", "snow"],
    "dbt": ["dbt", "data build tool"],
    "airflow": ["airflow", "apache airflow"],
    "etl pipelines": ["etl", "extract transform load", "data pipelines", "etl pipelines"],
    "incremental loads": ["incremental", "incremental loads", "incremental refresh", "cdc"],
    "docker": ["docker", "containerization", "containers"],
    "kubernetes": ["kubernetes", "k8s", "container orchestration"],
    "terraform": ["terraform", "iac", "infrastructure as code"],
    "ansible": ["ansible", "config management"],
    "powerbi": ["powerbi", "power bi", "power-bi"],
    "tableau": ["tableau"],
    "machine learning": ["ml", "machine learning", "ai/ml"],
    "scikit-learn": ["scikit-learn", "sklearn", "scikit learn"],
    "xgboost": ["xgboost", "xg boost", "gradient boosting"],
    "nlp": ["nlp", "natural language processing", "text analytics"],
    "pandas": ["pandas", "python pandas"],
    "python scripts": ["python", "python scripting", "python scripts"],
    "ci/cd": ["ci/cd", "cicd", "ci cd", "continuous integration", "continuous deployment"],
    "s3": ["s3", "aws s3", "amazon s3"],
    "ec2": ["ec2", "aws ec2"],
    "lambda": ["lambda", "aws lambda", "serverless"],
    "glue": ["glue", "aws glue"],
    "scrum": ["scrum", "scrum master"],
    "agile": ["agile", "agile methodology"],
    "stakeholder management": ["stakeholder management", "stakeholder mgmt"],
    "dimensional modeling": ["dimensional modeling", "star schema", "dim modeling"],
    "bash shell": ["bash", "bash shell", "shell scripting", "linux"],
}


class NLPSkillParser:
    """Parses free-text to extract and match canonical skills."""

    def __init__(self, db: Session):
        self.db = db
        self.skills: List[Skill] = []
        self.skill_docs: List[str] = []
        self.vectorizer = TfidfVectorizer(
            lowercase=True,
            token_pattern=r"(?u)\b\w[\w\-/\.]+\b",
            ngram_range=(1, 3),
            max_features=5000,
        )
        self._build_index()

    def _build_index(self):
        """Build TF-IDF index from skill taxonomy + synonyms."""
        self.skills = self.db.query(Skill).all()
        if not self.skills:
            return

        # Build a "document" for each skill: canonical_name + synonyms + category + coe
        for skill in self.skills:
            parts = [
                skill.canonical_name or "",
                skill.category or "",
                skill.coe or "",
                skill.subcategory or "",
            ]
            # Add synonyms from the map
            key = (skill.canonical_name or "").lower()
            if key in SYNONYM_MAP:
                parts.extend(SYNONYM_MAP[key])

            self.skill_docs.append(" ".join(parts).lower())

        if self.skill_docs:
            self.tfidf_matrix = self.vectorizer.fit_transform(self.skill_docs)

    def parse(self, free_text: str, top_k: int = 10, threshold: float = 0.05) -> List[Dict]:
        """
        Parse a free-text description and return matched skills.

        Args:
            free_text: Raw skill requirement text from SOW / pipeline demand
            top_k: Maximum number of skills to return
            threshold: Minimum cosine similarity to include

        Returns:
            List of dicts: [{skill_id, canonical_name, coe, similarity}]
        """
        if not self.skills or not free_text:
            return []

        # Vectorize the query
        query_vec = self.vectorizer.transform([free_text.lower()])
        similarities = cosine_similarity(query_vec, self.tfidf_matrix).flatten()

        # Rank by similarity
        top_indices = np.argsort(similarities)[::-1][:top_k]

        results = []
        for idx in top_indices:
            score = float(similarities[idx])
            if score < threshold:
                continue
            skill = self.skills[idx]
            results.append({
                "skill_id": skill.skill_id,
                "canonical_name": skill.canonical_name,
                "coe": skill.coe,
                "category": skill.category,
                "similarity": round(score, 4),
            })

        return results

    def parse_and_save(self, request_id: str) -> List[Dict]:
        """Parse skills for a pipeline demand request and save parsed results to DB."""
        demand = self.db.query(PipelineDemand).filter(
            PipelineDemand.request_id == request_id
        ).first()
        if not demand or not demand.skills_required:
            return []

        results = self.parse(demand.skills_required)
        demand.skills_parsed = json.dumps([r["skill_id"] for r in results])
        self.db.commit()
        return results

    def parse_all_demands(self) -> Dict[str, List[Dict]]:
        """Parse all unprocessed pipeline demands."""
        demands = self.db.query(PipelineDemand).filter(
            PipelineDemand.skills_parsed.is_(None)
        ).all()

        results = {}
        for demand in demands:
            parsed = self.parse(demand.skills_required or "")
            demand.skills_parsed = json.dumps([r["skill_id"] for r in parsed])
            results[demand.request_id] = parsed

        self.db.commit()
        return results
