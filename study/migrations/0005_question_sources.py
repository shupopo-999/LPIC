import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("study", "0004_practice_submissions")]
    operations = [
        migrations.CreateModel(
            name="QuestionSource",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("slug", models.SlugField(unique=True, verbose_name="教材コード")),
                ("title", models.CharField(max_length=120, verbose_name="教材名")),
                ("credit", models.TextField(verbose_name="クレジット")),
                ("homepage", models.URLField(verbose_name="教材サイト")),
                ("license_name", models.CharField(max_length=80, verbose_name="ライセンス")),
                ("license_url", models.URLField(verbose_name="ライセンスURL")),
                ("usage_note", models.TextField(verbose_name="利用条件・編集内容")),
            ],
            options={"verbose_name": "問題の出典", "verbose_name_plural": "問題の出典"},
        ),
        migrations.AddField(model_name="question", name="source", field=models.ForeignKey(
            blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="questions",
            to="study.questionsource", verbose_name="出典")),
        migrations.AddField(model_name="question", name="source_key", field=models.CharField(
            blank=True, max_length=220, null=True, unique=True, verbose_name="教材内の識別子")),
        migrations.AddField(model_name="question", name="source_url", field=models.URLField(
            blank=True, max_length=500, verbose_name="原文のURL")),
        migrations.AddField(model_name="question", name="source_layout", field=models.JSONField(
            blank=True, default=dict, verbose_name="原文の表・書式")),
    ]
