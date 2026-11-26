from django.db import migrations


def add_exams(apps, schema_editor):
    levels = apps.get_model("study", "Level").objects.using(schema_editor.connection.alias)
    exams = apps.get_model("study", "Exam").objects.using(schema_editor.connection.alias)
    for number, codes in [(1, ["101", "102"]), (2, ["201", "202"])]:
        level, _ = levels.get_or_create(number=number)
        for code in codes:
            exams.get_or_create(code=code, defaults={"level": level})


class Migration(migrations.Migration):
    dependencies = [("study", "0001_initial")]
    operations = [migrations.RunPython(add_exams, migrations.RunPython.noop)]
