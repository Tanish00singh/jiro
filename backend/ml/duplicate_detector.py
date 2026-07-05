import logging
from typing import List
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)

class DuplicateDetector:
    def __init__(self):
        logger.info("Duplicate Detector initialized.")

    def detect(self, title: str, description: str, existing_issues: List) -> List[int]:
        """
        Calculates cosine similarity between a new issue (title + description)
        and all existing active issues.
        Returns a list of issue IDs with similarity > 0.75.
        """
        if not existing_issues:
            return []

        # Build list of texts: index 0 is the new issue
        new_text = f"{title} {description or ''}".strip()
        if not new_text:
            return []

        corpus = [new_text]
        issue_ids = []

        for issue in existing_issues:
            issue_text = f"{issue.title} {issue.description or ''}".strip()
            corpus.append(issue_text)
            issue_ids.append(issue.id)

        try:
            # Fit and transform
            vectorizer = TfidfVectorizer(stop_words='english', min_df=1)
            tfidf_matrix = vectorizer.fit_transform(corpus)

            # Compute similarities between index 0 (new) and the rest
            # tfidf_matrix[0:1] extracts the first row as a 2D matrix
            # tfidf_matrix[1:] extracts the remaining rows
            similarities = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:])[0]

            similar_issue_ids = []
            for idx, similarity_score in enumerate(similarities):
                if similarity_score > 0.75:
                    similar_issue_ids.append(issue_ids[idx])
                    logger.info(
                        f"Duplicate warning: Issue {issue_ids[idx]} has similarity "
                        f"{similarity_score:.4f} with new issue"
                    )

            return similar_issue_ids

        except Exception as e:
            logger.error(f"Error executing duplicate detection: {e}")
            return []
