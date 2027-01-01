"""Small, synthetic sanity-check set; not independent research or real-world accuracy."""
from resume_app.skills import discover
from resume_app.matching import rank_roles

CASES = [
    ("Data Analyst", "Excel, SQL, Power BI, Statistics", "Created a dashboard and cleaned sales data."),
    ("Frontend Developer", "HTML, CSS, JavaScript, React", "Built a responsive college website with Git."),
    ("Backend Developer", "Python, Flask, SQL, REST APIs, Git", "Created a database schema for a booking application."),
    ("Machine Learning Engineer", "Python, scikit-learn, machine learning, statistics, model evaluation", "Cleaned a dataset and compared model performance."),
    ("Digital Marketing Analyst", "Google Analytics, digital marketing, A/B testing, Excel", "Presented campaign results."),
    ("UI/UX Designer", "Figma, user research, prototyping, UI design", "Designed a mockup for a student app."),
    ("Software QA Engineer", "Testing, Selenium, Python, Git, SQL", "Verified application features and fixed bugs."),
    ("Data Engineer", "SQL, Python, ETL, database design, data preprocessing", "Built data pipelines for CSV records."),
]


def main():
    top1 = top3 = 0
    for expected, terms, projects in CASES:
        profile = {"skills": terms, "projects": projects}
        ranked = rank_roles(profile, discover(profile))
        names = [r["name"] for r in ranked]
        top1 += names[0] == expected
        top3 += expected in names[:3]
        print(f"{expected:28} | predicted {names[0]:28} | top three: {expected in names[:3]}")
    print(f"Top-1 sanity checks: {top1}/{len(CASES)}; Top-3: {top3}/{len(CASES)}")
    print("These cases were designed around the same curated dataset; never interpret this as generalization accuracy.")


if __name__ == "__main__":
    main()
