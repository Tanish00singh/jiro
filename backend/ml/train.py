import os
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report

# Synthetic issue title + description samples for priority training
SAMPLES = [
    # CRITICAL (System crash, blocker, outage)
    ("App crashes on login screen", "CRITICAL"),
    ("Production database connection outage", "CRITICAL"),
    ("Payment gateway failing for all checkouts", "CRITICAL"),
    ("Critical security vulnerability allows remote code execution", "CRITICAL"),
    ("Billing system double charging users", "CRITICAL"),
    ("Auth service down - users cannot log in at all", "CRITICAL"),
    ("API gateway throwing 500 error for all endpoints", "CRITICAL"),
    ("Data loss occurring during customer signups", "CRITICAL"),
    ("Frontend bundles fail to load on production CDN", "CRITICAL"),
    ("Crash when uploading files larger than 1MB", "CRITICAL"),
    ("Fatal memory leak in worker queue crashes container", "CRITICAL"),
    ("SSL certificate expired on main domain", "CRITICAL"),
    ("Blocker: cannot create projects or add issues", "CRITICAL"),
    ("Deadlock in transaction database on concurrency test", "CRITICAL"),
    ("Admin page inaccessible after latest deploy", "CRITICAL"),
    ("Search index corrupt and crashing search query engine", "CRITICAL"),
    ("CSS files loading as text causing browser security block", "CRITICAL"),
    ("WebSocket disconnection crashes user browser tab", "CRITICAL"),
    ("Critical data leak - passwords visible in debug logs", "CRITICAL"),
    ("All cron jobs stopped executing on server", "CRITICAL"),

    # HIGH (Major features broken, major slowdowns, performance issues)
    ("Search query takes 30 seconds to respond", "HIGH"),
    ("Analytics dashboard showing zero data for members", "HIGH"),
    ("Password reset link sends expired tokens", "HIGH"),
    ("Export CSV fails when issue list is large", "HIGH"),
    ("Webhook requests failing with timeout errors", "HIGH"),
    ("Notification email dispatch delayed by 1 hour", "HIGH"),
    ("Profile image upload fails to crop correctly", "HIGH"),
    ("Sprint progress calculation returns wrong percentage", "HIGH"),
    ("Workload chart crashes for project owners", "HIGH"),
    ("Duplicate warning banner not displaying in UI", "HIGH"),
    ("Slow SQL query on issue status update", "HIGH"),
    ("JWT access token expires too quickly or doesn't refresh", "HIGH"),
    ("Role permission check bypass for project updates", "HIGH"),
    ("CORS error blocking requests from staging env", "HIGH"),
    ("Memory consumption grows continuously on long tasks", "HIGH"),
    ("Search returns issues from other projects", "HIGH"),
    ("Burndown chart starts on wrong day", "HIGH"),
    ("Database connection pool exhaust under moderate load", "HIGH"),
    ("Password field in settings allows blank values", "HIGH"),
    ("Comments failing to submit if body has special characters", "HIGH"),

    # MEDIUM (Minor feature bugs, UI alignment, normal enhancement requests)
    ("Add filter by sprint in issue list", "MEDIUM"),
    ("Rich text formatting for issue descriptions", "MEDIUM"),
    ("Display user avatar beside assignee dropdown", "MEDIUM"),
    ("Default order of comments should be oldest first", "MEDIUM"),
    ("Need support for dark mode toggle in navbar", "MEDIUM"),
    ("Email template needs updated branding logo", "MEDIUM"),
    ("CSV export header column formatting issues", "MEDIUM"),
    ("Help page layout misaligned on mobile screens", "MEDIUM"),
    ("Add keyboard shortcut to save issue updates", "MEDIUM"),
    ("Filter by project owner in global search", "MEDIUM"),
    ("Remember user last selected project tab on login", "MEDIUM"),
    ("Add tooltip to priority badges showing definitions", "MEDIUM"),
    ("Increase max upload size for profile photos to 5MB", "MEDIUM"),
    ("Pagination controls look cluttered on small displays", "MEDIUM"),
    ("Export audit logs button should be deactivated for members", "MEDIUM"),
    ("Add sprint name to issue details header", "MEDIUM"),
    ("Highlight matching terms in duplicate detector list", "MEDIUM"),
    ("Include total comment count in project card info", "MEDIUM"),
    ("Reset password form lacks minimum length validation info", "MEDIUM"),
    ("Show server build version in footer info", "MEDIUM"),

    # LOW (Spelling errors, cosmetic tweaks, suggestions, non-essential enhancements)
    ("Typo in onboarding modal description text", "LOW"),
    ("Color of DONE label should be slightly darker green", "LOW"),
    ("Change wording of delete project confirmation message", "LOW"),
    ("Nice to have: confetti animation on sprint completion", "LOW"),
    ("Update FAQ page section about AI priorities", "LOW"),
    ("Footer copyright year should be updated dynamically", "LOW"),
    ("Minor styling tweak for closed issue title strikeout", "LOW"),
    ("Add link to documentation page in developer settings", "LOW"),
    ("Placeholder text in search input has spelling mistake", "LOW"),
    ("Hover state on project card shadow could be smoother", "LOW"),
    ("Add social share link placeholders to help center", "LOW"),
    ("Show welcome banner only on first-time logins", "LOW"),
    ("Trivial text alignment fix on project settings header", "LOW"),
    ("Rename 'Similar Issues' title to 'Potential Duplicates'", "LOW"),
    ("Slight border radius adjustment for button elements", "LOW"),
    ("Change default user avatar placeholder icon", "LOW"),
    ("Spellcheck validation error messages in registration form", "LOW"),
    ("Support custom issue category tags list someday", "LOW"),
    ("Nice to have link to company blog in profile sidebar", "LOW"),
    ("Clarify error message wording when Redis cache is offline", "LOW"),
]

def train_and_save_model():
    # Split features and labels
    texts = [text for text, label in SAMPLES]
    labels = [label for text, label in SAMPLES]

    # Split train/test
    X_train, X_test, y_train, y_test = train_test_split(
        texts, labels, test_size=0.2, random_state=42, stratify=labels
    )

    # Build Pipeline: TF-IDF vectorizer + LogisticRegression
    pipeline = Pipeline([
        ('tfidf', TfidfVectorizer(stop_words='english', min_df=1, ngram_range=(1, 2))),
        ('clf', LogisticRegression(C=10.0, max_iter=200, random_state=42))
    ])

    print("Training the priority classifier model...")
    pipeline.fit(X_train, y_train)

    # Evaluate
    predictions = pipeline.predict(X_test)
    print("\nClassification Report:")
    print(classification_report(y_test, predictions))

    # Save serialized model file
    model_dir = os.path.dirname(os.path.abspath(__file__))
    model_path = os.path.join(model_dir, "priority_model.pkl")
    joblib.dump(pipeline, model_path)
    print(f"Model saved successfully to: {model_path}")

if __name__ == "__main__":
    train_and_save_model()
