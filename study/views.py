import hashlib
import json
from uuid import UUID, uuid4

from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.paginator import Paginator
from django.db.models import Count, Max, Min, OuterRef, Q, Subquery
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .accounts import claim_guest_history
from .models import Exam, Level, Question, QuestionSource, Submission, Topic


EXAM_DESCRIPTIONS = {
    "101": ("terminal", "システム構成、Linuxコマンド、ファイル操作"),
    "102": ("sliders", "シェル、ユーザー管理、ネットワークの基礎"),
    "201": ("layers", "カーネル、ストレージ、システムの運用管理"),
    "202": ("network", "DNS、Webサーバー、ネットワークサービス"),
}
GUEST_SESSION_AGE = 365 * 24 * 60 * 60


def _owner(request):
    key = "study_guest_id"
    if request.user.is_authenticated:
        if key in request.session:
            claim_guest_history(request, request.user)
        return {"learner_id": request.user.pk}
    if key not in request.session:
        request.session[key] = str(uuid4())
        request.session.set_expiry(GUEST_SESSION_AGE)
    return {"guest_id": request.session[key]}


def _latest_graded(attempts):
    graded = attempts.exclude(assessment="")
    latest_id = graded.filter(question_id=OuterRef("question_id")).order_by("-submitted_at", "-pk").values("pk")[:1]
    return graded.filter(pk=Subquery(latest_id))


def _exam_progress(queryset, attempts):
    questions = Question.objects.exclude(correct_option="").filter(exam_id=OuterRef("pk")).order_by("pk")
    unanswered = questions.exclude(pk__in=attempts.order_by().values("question_id"))
    exams = list(queryset.select_related("level").annotate(
        total=Count("questions", filter=Q(questions__correct_option__in="ABCD")),
        first_id=Subquery(questions.values("pk")[:1]),
        unanswered_id=Subquery(unanswered.values("pk")[:1]),
    ).order_by("level__number", "code"))
    scores = {row["question__exam_id"]: row for row in attempts.order_by().values("question__exam_id").annotate(
        answered=Count("question_id", distinct=True, filter=~Q(question__correct_option="")), scored=Count("is_correct"),
        correct=Count("pk", filter=Q(is_correct=True)),
    )}
    reviews = dict(_latest_graded(attempts).filter(assessment=Submission.Assessment.REVIEW)
                   .order_by().values("question__exam_id").annotate(n=Count("pk"))
                   .values_list("question__exam_id", "n"))
    for exam in exams:
        exam.icon, exam.summary = EXAM_DESCRIPTIONS.get(exam.code, ("book", ""))
        score = scores.get(exam.pk, {})
        exam.answered = score.get("answered", 0)
        exam.scored = score.get("scored", 0)
        exam.correct = score.get("correct", 0)
        exam.accuracy = round(100 * exam.correct / exam.scored) if exam.scored else None
        exam.review_count = reviews.get(exam.pk, 0)
        exam.progress = exam.answered * 100 // exam.total if exam.total else 0
        exam.resume_id = exam.unanswered_id or exam.first_id
    return exams


@never_cache
@require_GET
@login_required(login_url="study:login")
def home(request):
    attempts = Submission.objects.filter(**_owner(request))
    exams = _exam_progress(Exam.objects.all(), attempts)
    last_exam = attempts.values_list("question__exam_id", flat=True).first()
    unfinished = [exam for exam in exams if exam.unanswered_id]
    resume = next((exam for exam in unfinished if exam.pk == last_exam), None)
    if resume is None:
        resume = next(iter(unfinished), None) or next((exam for exam in exams if exam.total), None)
    levels = list(Level.objects.filter(exams__isnull=False).distinct())
    selected_level = next((lv.number for lv in levels if str(lv.number) == request.GET.get("level")), None)
    scored = sum(exam.scored for exam in exams)
    correct = sum(exam.correct for exam in exams)
    return render(request, "study/home.html", {
        "levels": levels,
        "selected_level": selected_level,
        "exams": [exam for exam in exams if selected_level is None or exam.level.number == selected_level],
        "total_questions": sum(exam.total for exam in exams),
        "answered_count": sum(exam.answered for exam in exams),
        "scored_count": scored, "correct_count": correct, "accuracy": round(100 * correct / scored) if scored else None,
        "review_count": sum(exam.review_count for exam in exams),
        "resume_id": resume.resume_id if resume else None,
    })


@require_GET
def exam_detail(request, pk):
    attempts = Submission.objects.filter(**_owner(request))
    exams = _exam_progress(Exam.objects.filter(pk=pk), attempts.filter(question__exam_id=pk))
    if not exams:
        raise Http404
    exam = exams[0]
    questions = exam.questions.exclude(correct_option="").order_by("pk")
    topics = list(exam.topics.annotate(total=Count("questions", filter=Q(questions__correct_option__in="ABCD"))).order_by("code"))
    answered = dict(attempts.filter(question__exam=exam).order_by().values("question__topic_id")
                    .annotate(n=Count("question_id", distinct=True)).values_list("question__topic_id", "n"))
    for topic in topics:
        topic.answered = answered.get(topic.pk, 0)
    search = request.GET.get("q", "").replace("\x00", "").strip()
    sources = list(QuestionSource.objects.filter(questions__exam=exam).distinct().order_by("title"))
    source = request.GET.get("source", "")
    if source not in {"local", *(item.slug for item in sources)}:
        source = ""
    context = {"exam": exam, "topics": topics, "q": search, "source": source, "sources": sources}
    if not (search or source):
        return render(request, "study/exam.html", context)
    if search:
        questions = questions.filter(Q(quiz_prompt__icontains=search) | Q(prompt__icontains=search) |
                                     Q(topic__name__icontains=search) | Q(topic__code__icontains=search))
    if source == "local":
        questions = questions.filter(source__isnull=True)
    elif source:
        questions = questions.filter(source__slug=source)
    questions = questions.select_related("topic").only("pk", "prompt", "quiz_prompt", "topic__code", "topic__name")
    page = Paginator(questions, 15).get_page(request.GET.get("page"))
    page_ids = [question.pk for question in page]
    attempts = attempts.filter(question_id__in=page_ids)
    statuses = dict.fromkeys(attempts.values_list("question_id", flat=True), "answered")
    statuses.update(_latest_graded(attempts).values_list("question_id", "assessment"))
    for question in page:
        question.status = statuses.get(question.pk, "new")
    return render(request, "study/exam.html", {**context, "page_obj": page})


@require_GET
def topic_practice(request, pk, topic_pk):
    topic = get_object_or_404(Topic, pk=topic_pk, exam_id=pk)
    questions = topic.questions.exclude(correct_option="").order_by("pk")
    seen = Submission.objects.filter(**_owner(request), question__topic=topic).order_by().values("question_id")
    question = questions.exclude(pk__in=seen).first() or questions.first()
    if question is None:
        return redirect("study:exam", pk)
    return redirect(reverse("study:question", args=[question.pk]) + "?scope=topic")


def _navigation(request, question):
    questions = Question.objects.filter(exam_id=question.exam_id).exclude(correct_option="")
    by_topic = request.GET.get("scope") == "topic" and question.topic_id is not None
    if by_topic:
        questions = questions.filter(topic_id=question.topic_id)
    stats = questions.aggregate(
        position=Count("pk", filter=Q(pk__lte=question.pk)), total=Count("pk"),
        previous_id=Max("pk", filter=Q(pk__lt=question.pk)), next_id=Min("pk", filter=Q(pk__gt=question.pk)),
    )
    return {"question": question, "exam": question.exam, "objective": question.objective,
            "scope_query": "?scope=topic" if by_topic else "", "by_topic": by_topic, **stats}


@require_http_methods(["GET", "POST"])
def practice(request, pk):
    question = get_object_or_404(Question.objects.select_related("exam__level", "topic", "source").exclude(correct_option=""), pk=pk)
    owner = _owner(request)
    owner_field, identity = next(iter(owner.items()))
    choices = question.options
    version = hashlib.sha256(json.dumps([question.quiz_prompt, choices, question.correct_option], ensure_ascii=False).encode()).hexdigest()
    signer = signing.Signer(salt=f"study.attempt.{owner_field}.{identity}.{question.pk}.{version}")
    response = ""
    error = ""
    token = request.POST.get("attempt_token", "")
    if request.method == "POST":
        reveal = request.POST.get("action") == "reveal"
        response = request.POST.get("response", "")
        try:
            attempt_id = UUID(signer.unsign(token))
        except (ValueError, signing.BadSignature):
            error = "ページが更新されました。回答を確認して、もう一度送信してください。"
            token = ""
        else:
            if not reveal and (len(request.POST.getlist("response")) != 1 or response not in choices):
                error = "4つの選択肢から1つ選んでください。"
            else:
                correct = not reveal and response == question.correct_option
                attempt, _ = Submission.objects.get_or_create(
                    attempt_id=attempt_id, question=question, **owner,
                    defaults={"response": "わからない" if reveal else choices[response], "is_correct": correct,
                              "expected_response": choices[question.correct_option],
                              "assessment": Submission.Assessment.UNDERSTOOD if correct else Submission.Assessment.REVIEW},
                )
                if "guest_id" in owner:
                    request.session.set_expiry(GUEST_SESSION_AGE)
                suffix = "?scope=topic" if request.GET.get("scope") == "topic" else ""
                return redirect(reverse("study:result", args=[attempt.pk]) + suffix)
    return render(request, "study/question.html", {
        **_navigation(request, question), "choices": choices, "error": error,
        "response": response, "attempt_token": token or signer.sign(str(uuid4())),
    })


@require_GET
def random_question(request):
    questions = Question.objects.exclude(correct_option="")
    exam = None
    exam_id = request.GET.get("exam")
    if exam_id is not None:
        try:
            exam_pk = int(exam_id)
        except ValueError:
            raise Http404 from None
        exam = get_object_or_404(Exam, pk=exam_pk)
        questions = questions.filter(exam=exam)
    question_id = questions.order_by("?").values_list("pk", flat=True).first()
    if question_id is not None:
        return redirect("study:question", question_id)
    return redirect("study:exam", exam.pk) if exam else redirect("study:home")


def _own_submission(request, pk):
    return get_object_or_404(
        Submission.objects.select_related("question__exam__level", "question__source", "question__topic"),
        pk=pk, **_owner(request),
    )


@require_GET
def result(request, pk):
    submission = _own_submission(request, pk)
    return render(request, "study/result.html", {
        **_navigation(request, submission.question), "submission": submission, "prompt": submission.question.content,
    })


@require_POST
def grade(request, pk):
    submission = _own_submission(request, pk)
    assessment = request.POST.get("assessment")
    if assessment not in Submission.Assessment.values:
        return HttpResponseBadRequest("指定された自己評価は使用できません。")
    submission.assessment = assessment
    submission.save(update_fields=["assessment"])
    suffix = "?scope=topic" if request.GET.get("scope") == "topic" else ""
    return redirect(reverse("study:result", args=[pk]) + suffix)


@require_GET
def history(request):
    attempts = Submission.objects.filter(**_owner(request)).select_related("question__exam__level")
    filter_name = "review" if request.GET.get("filter") == "review" else "all"
    if filter_name == "review":
        attempts = _latest_graded(attempts).filter(assessment=Submission.Assessment.REVIEW)
    page = Paginator(attempts, 15).get_page(request.GET.get("page"))
    return render(request, "study/history.html", {"page_obj": page, "filter_name": filter_name})
