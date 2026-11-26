import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("study", "0003_original_practice_questions")]

    operations = [
        migrations.AlterField(
            model_name="submission",
            name="learner",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.CASCADE,
                related_name="study_submissions", to=settings.AUTH_USER_MODEL, verbose_name="学習者",
            ),
        ),
        migrations.AddField(
            model_name="submission",
            name="guest_id",
            field=models.UUIDField(blank=True, db_index=True, editable=False, null=True, verbose_name="ゲスト識別子"),
        ),
        migrations.AddField(
            model_name="submission",
            name="attempt_id",
            field=models.UUIDField(blank=True, editable=False, null=True, unique=True, verbose_name="送信識別子"),
        ),
        migrations.AddField(
            model_name="submission",
            name="assessment",
            field=models.CharField(
                blank=True, choices=[("understood", "理解できた"), ("review", "要復習")],
                max_length=10, verbose_name="自己評価",
            ),
        ),
        migrations.AddConstraint(
            model_name="submission",
            constraint=models.CheckConstraint(
                condition=(models.Q(learner__isnull=False, guest_id__isnull=True)
                           | models.Q(learner__isnull=True, guest_id__isnull=False)),
                name="study_submission_single_owner",
            ),
        ),
    ]
