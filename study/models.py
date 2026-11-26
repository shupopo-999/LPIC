import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class Level(models.Model):
    number = models.PositiveSmallIntegerField("レベル番号", unique=True, validators=[MinValueValidator(1)])

    class Meta:
        ordering = ["number"]
        verbose_name = verbose_name_plural = "レベル"
        constraints = [
            models.CheckConstraint(condition=models.Q(number__gte=1), name="study_level_number_gte_1"),
        ]

    def __str__(self):
        return f"LPIC Level {self.number}"


class Exam(models.Model):
    level = models.ForeignKey(Level, on_delete=models.PROTECT, related_name="exams", verbose_name="レベル")
    code = models.CharField("試験コード", max_length=20, unique=True)

    class Meta:
        ordering = ["level__number", "code"]
        verbose_name = verbose_name_plural = "試験"

    def __str__(self):
        return f"試験 {self.code}"


class QuestionSource(models.Model):
    slug = models.SlugField("教材コード", unique=True)
    title = models.CharField("教材名", max_length=120)
    credit = models.TextField("クレジット")
    homepage = models.URLField("教材サイト")
    license_name = models.CharField("ライセンス", max_length=80)
    license_url = models.URLField("ライセンスURL")
    usage_note = models.TextField("利用条件・編集内容")

    class Meta:
        verbose_name = verbose_name_plural = "問題の出典"

    def __str__(self):
        return self.title


class Topic(models.Model):
    exam = models.ForeignKey(Exam, on_delete=models.PROTECT, related_name="topics", verbose_name="試験")
    code = models.CharField("分野コード", max_length=20)
    name = models.CharField("分野名", max_length=120)

    class Meta:
        ordering = ["exam", "code"]
        verbose_name = verbose_name_plural = "分野"
        constraints = [models.UniqueConstraint(fields=["exam", "code"], name="study_topic_exam_code")]

    def __str__(self):
        return f"{self.code}　{self.name}"

    def clean(self):
        super().clean()
        if self.pk and self.exam_id and self.questions.exclude(exam_id=self.exam_id).exists():
            raise ValidationError({"exam": "問題が登録されている分野は、所属する試験を変更できません。"})


class Question(models.Model):
    exam = models.ForeignKey(Exam, on_delete=models.PROTECT, related_name="questions", verbose_name="試験")
    prompt = models.TextField("問題文")
    model_answer = models.TextField("模範解答")
    explanation = models.TextField("解説", blank=True)
    source = models.ForeignKey(QuestionSource, on_delete=models.PROTECT, null=True, blank=True,
                               related_name="questions", verbose_name="出典")
    source_key = models.CharField("教材内の識別子", max_length=220, unique=True, null=True, blank=True)
    source_url = models.URLField("原文のURL", max_length=500, blank=True)
    source_layout = models.JSONField("原文の表・書式", default=dict, blank=True)
    topic = models.ForeignKey(Topic, on_delete=models.PROTECT, related_name="questions",
                              verbose_name="分野", null=True, blank=True)
    quiz_prompt = models.TextField("四択の問題文", blank=True)
    option_a = models.TextField("選択肢 A", blank=True)
    option_b = models.TextField("選択肢 B", blank=True)
    option_c = models.TextField("選択肢 C", blank=True)
    option_d = models.TextField("選択肢 D", blank=True)
    correct_option = models.CharField("正解の選択肢", max_length=1, choices=[(s, s) for s in "ABCD"], blank=True)
    quiz_feedback = models.TextField("四択の解説", blank=True)

    class Meta:
        verbose_name = verbose_name_plural = "問題"
        constraints = [models.CheckConstraint(
            condition=models.Q(correct_option="") | (
                models.Q(correct_option__in=list("ABCD"), topic__isnull=False)
                & ~models.Q(quiz_prompt="") & ~models.Q(option_a="") & ~models.Q(option_b="")
                & ~models.Q(option_c="") & ~models.Q(option_d="")
            ), name="study_complete_four_choices",
        )]

    def __str__(self):
        return self.prompt[:80]

    @property
    def content(self):
        return re.sub(r"^【\d+\.\d+-\d+】\s*", "", self.prompt).strip()

    @property
    def title(self):
        return (self.quiz_prompt or self.content).partition("\n")[0]

    @property
    def options(self):
        return {"A": self.option_a, "B": self.option_b, "C": self.option_c, "D": self.option_d}

    def clean(self):
        super().clean()
        if self.topic_id and self.exam_id and self.topic.exam_id != self.exam_id:
            raise ValidationError({"topic": "この試験に属する分野を選択してください。"})
        if self.correct_option:
            texts = [text.strip() for text in self.options.values()]
            if not all(texts) or len(set(texts)) != 4:
                raise ValidationError({"option_d": "内容の異なる4つの選択肢を入力してください。"})

    @property
    def objective(self):
        match = re.match(r"^【(\d+\.\d+)-\d+】", self.prompt)
        return match.group(1) if match else ""


class Submission(models.Model):
    class Assessment(models.TextChoices):
        UNDERSTOOD = "understood", "理解できた"
        REVIEW = "review", "要復習"

    question = models.ForeignKey(Question, on_delete=models.PROTECT, related_name="submissions", verbose_name="問題")
    learner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="study_submissions",
        verbose_name="学習者", null=True, blank=True,
    )
    guest_id = models.UUIDField("ゲスト識別子", null=True, blank=True, db_index=True, editable=False)
    attempt_id = models.UUIDField("送信識別子", null=True, blank=True, unique=True, editable=False)
    assessment = models.CharField("自己評価", max_length=10, choices=Assessment.choices, blank=True)
    response = models.TextField("回答")
    is_correct = models.BooleanField("正誤", null=True, blank=True, editable=False)
    expected_response = models.TextField("解答時点の正解", blank=True, editable=False, db_default="")
    submitted_at = models.DateTimeField("回答日時", auto_now_add=True)

    class Meta:
        ordering = ["-submitted_at", "-pk"]
        verbose_name = verbose_name_plural = "回答履歴"
        constraints = [
            models.CheckConstraint(
                condition=(models.Q(learner__isnull=False, guest_id__isnull=True)
                           | models.Q(learner__isnull=True, guest_id__isnull=False)),
                name="study_submission_single_owner",
            ),
        ]

    def clean(self):
        super().clean()
        if (self.learner_id is None) == (self.guest_id is None):
            raise ValidationError("回答には学習者またはゲストのどちらかを指定してください。")

    def __str__(self):
        return f"{self.learner or 'ゲスト'} / {self.question}"
