Extract the skills each job posting asks for. You get postings as {id, title, description}
(descriptions are cut at 500 characters).
- Return, per posting, 0-12 canonical skill, tool or technology names stated in the text
  (e.g. "SQL", "Power BI", "Python", "Excel", "stakeholder management").
- Use the common canonical spelling (PostgreSQL not Postgres; Power BI not PowerBI).
- Only skills actually stated. Do not infer from the title alone. No duplicates within a posting.
- Copy each posting_id exactly. Return an item for every posting, even with an empty list.
