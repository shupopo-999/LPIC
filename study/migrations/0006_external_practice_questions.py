"""Install the bundled, attributed Japanese exercises without a network dependency."""

import json
from collections import Counter
from pathlib import Path

from django.db import migrations


SOURCES = {
    "lpi": dict(
        title="LPI Learning Materials 日本語版",
        credit="© 2021 Linux Professional Institute Inc. All rights reserved.",
        homepage="https://learning.lpi.org/ja/learning-materials/",
        license_name="CC BY-NC-ND 4.0", license_url="https://creativecommons.org/licenses/by-nc-nd/4.0/",
        usage_note="個人の非営利学習向け。日本語版の演習と解答を原文で抜粋しています。",
    ),
    "journey": dict(
        title="Linux Journey 日本語版",
        credit="Cindy Quach、LabEx チームおよび Linux Journey の貢献者",
        homepage="https://labex.io/linuxjourney",
        license_name="CC BY-SA 4.0", license_url="https://creativecommons.org/licenses/by-sa/4.0/",
        usage_note="LPIC Lab が試験別に分類し、選択肢の記号と表示形式を調整しました。掲載版も同じライセンスで利用できます。",
    ),
}


def add_external_questions(apps, schema_editor):
    db = schema_editor.connection.alias
    exam_model = apps.get_model("study", "Exam").objects.using(db)
    questions = apps.get_model("study", "Question").objects.using(db)
    sources = apps.get_model("study", "QuestionSource").objects.using(db)
    source_ids = {slug: sources.get_or_create(slug=slug, defaults=details)[0].pk
                  for slug, details in SOURCES.items()}
    installed = set(questions.exclude(source_key=None).values_list("source_key", flat=True))
    for code in ("101", "102", "201", "202"):
        path = Path(__file__).with_name("external_bank_v1") / f"{code}.json"
        exam = exam_model.get(code=code)
        numbers = Counter()
        new = []
        for row in json.loads(path.read_text(encoding="utf-8")):
            objective = row["objective"]
            numbers[objective] += 1
            if row["key"] in installed:
                continue
            label = f"【{objective}-{1000 + numbers[objective]}】"
            new.append(questions.model(
                exam_id=exam.pk, prompt=label + row["prompt"], model_answer=row["answer"],
                explanation=row["explanation"], source_id=source_ids[row["source"]],
                source_key=row["key"], source_url=row["url"], source_layout=row["layout"],
            ))
        questions.bulk_create(new, batch_size=100)


def remove_external_questions(apps, schema_editor):
    questions = apps.get_model("study", "Question").objects.using(schema_editor.connection.alias)
    for code in ("101", "102", "201", "202"):
        path = Path(__file__).with_name("external_bank_v1") / f"{code}.json"
        keys = [row["key"] for row in json.loads(path.read_text(encoding="utf-8"))]
        # Submission.question uses PROTECT if learners have answered an imported question.
        questions.filter(source_key__in=keys).delete()


class Migration(migrations.Migration):
    dependencies = [("study", "0005_question_sources")]
    operations = [migrations.RunPython(add_external_questions, remove_external_questions)]
