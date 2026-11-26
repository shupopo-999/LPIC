from django import forms
from django.contrib import admin

from .models import Exam, Level, Question, QuestionSource, Submission, Topic


@admin.register(Level)
class LevelAdmin(admin.ModelAdmin):
    list_display = ["__str__"]


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ["code", "level"]
    list_filter = ["level"]
    search_fields = ["code"]


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "exam"]
    list_filter = ["exam"]
    search_fields = ["code", "name"]


class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = "__all__"
        widgets = {name: forms.Textarea(attrs={"rows": 2}) for name in
                   ("quiz_prompt", "option_a", "option_b", "option_c", "option_d", "quiz_feedback")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("topic", "quiz_prompt", "option_a", "option_b", "option_c", "option_d", "correct_option"):
            self.fields[name].required = True
        self.fields["prompt"].required = False
        self.fields["model_answer"].required = False

    def clean(self):
        data = super().clean()
        if not data.get("prompt"):
            data["prompt"] = data.get("quiz_prompt", "")
        if not data.get("model_answer") and data.get("correct_option"):
            data["model_answer"] = data.get("option_" + data["correct_option"].lower(), "")
        return data


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    form = QuestionForm
    list_display = ["title", "exam", "topic"]
    list_filter = ["exam__level", "exam", "topic", "source"]
    list_select_related = ["exam", "topic"]
    search_fields = ["quiz_prompt", "prompt", "topic__name"]
    fieldsets = [
        (None, {"fields": ["exam", "topic", "quiz_prompt", "option_a", "option_b", "option_c", "option_d",
                           "correct_option", "quiz_feedback"]}),
        ("参考資料・原文", {"fields": ["prompt", "model_answer", "explanation", "source", "source_url"],
                          "classes": ["collapse"]}),
    ]

    def save_model(self, request, obj, form, change):
        if change and obj.source_layout:
            if "prompt" in form.changed_data:
                for key in ("prompt", "intro", "context"):
                    obj.source_layout.pop(key, None)
            if "model_answer" in form.changed_data:
                obj.source_layout.pop("answer", None)
        super().save_model(request, obj, form, change)


admin.site.register(QuestionSource)


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ["question", "learner", "is_correct", "submitted_at"]
    list_filter = ["question__exam", "is_correct", "submitted_at"]
    autocomplete_fields = ["question", "learner"]
    readonly_fields = ["submitted_at", "is_correct", "expected_response"]
