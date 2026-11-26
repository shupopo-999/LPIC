"""Original exercises for LPIC 101/102 (5.0) and 201/202 (4.5).

Objective weights follow the LPI blueprints published at
https://www.lpi.org/our-certifications/exam-101-102-objectives/ and
https://www.lpi.org/our-certifications/exam-201-202-objectives/.
"""

import json
from collections import Counter
from pathlib import Path

from django.db import migrations


def add_practice_questions(apps, schema_editor):
    exams = apps.get_model("study", "Exam").objects.using(schema_editor.connection.alias)
    questions = apps.get_model("study", "Question").objects.using(schema_editor.connection.alias)
    bank_dir = Path(__file__).with_name("practice_bank_v1")

    for code in ("101", "102", "201", "202"):
        exam = exams.get(code=code)
        rows = json.loads((bank_dir / f"{code}.json").read_text(encoding="utf-8"))
        objective_counts = Counter()
        for row in rows:
            objective = row["objective"]
            objective_counts[objective] += 1
            label = f"【{objective}-{objective_counts[objective]:02d}】"
            if questions.filter(exam=exam, prompt__startswith=label).exists():
                continue
            questions.create(
                exam=exam,
                prompt=label + row["prompt"],
                model_answer=row["model_answer"],
                explanation=row["explanation"],
            )


class Migration(migrations.Migration):
    dependencies = [("study", "0002_seed_exams")]
    # Keep questions and their learner submissions when rolling back this data migration.
    operations = [migrations.RunPython(add_practice_questions, migrations.RunPython.noop)]
