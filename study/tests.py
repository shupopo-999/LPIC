import json
from pathlib import Path
from secrets import token_urlsafe

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import identify_hasher
from django.test import Client, TestCase
from django.urls import reverse

from .admin import QuestionForm
from .models import Exam, Level, Question, Submission, Topic


class PracticeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.learner = get_user_model().objects.create_user(username="practice-learner")
        level = Level.objects.create(number=3)
        cls.exam = Exam.objects.create(level=level, code="demo")
        cls.topic = Topic.objects.create(exam=cls.exam, code="300", name="テスト分野")
        cls.question = Question.objects.create(
            exam=cls.exam, topic=cls.topic, prompt="旧形式の問題文", model_answer="比較用の模範解答",
            quiz_prompt="対象を選んでください。", option_a="甲", option_b="乙", option_c="丙", option_d="丁",
            correct_option="B", quiz_feedback="正解の理由を確認",
        )

    def setUp(self):
        self.client.force_login(self.learner)
        self.practice = reverse("study:question", args=[self.question.pk])

    def test_answer_is_private_and_double_submission_records_one_attempt(self):
        page = self.client.get(self.practice)
        self.assertEqual(page.context["choices"], self.question.options)
        self.assertContains(page, 'type="radio"', count=4)
        self.assertNotContains(page, "<textarea")
        self.assertNotContains(page, self.question.quiz_feedback)
        payload = {"attempt_token": page.context["attempt_token"], "response": "B"}
        result = self.client.post(self.practice, payload)
        self.assertEqual(result.status_code, 302)
        self.assertEqual(self.client.post(self.practice, payload).url, result.url)
        self.assertEqual(Submission.objects.count(), 1)
        self.assertContains(self.client.get(result.url), self.question.quiz_feedback)
        attempt = Submission.objects.get()
        self.assertEqual((attempt.response, attempt.expected_response, attempt.is_correct), ("乙", "乙", True))
        self.assertEqual(self.client.get(reverse("study:home")).context["accuracy"], 100)
        outsider = Client()
        self.assertEqual(outsider.get(result.url).status_code, 404)
        grade = reverse("study:grade", args=[Submission.objects.get().pk])
        self.assertEqual(outsider.post(grade, {"assessment": "understood"}).status_code, 404)

    def test_reveal_adds_review_and_later_understanding_removes_it(self):
        token = self.client.get(self.practice).context["attempt_token"]
        self.client.post(self.practice, {"action": "reveal", "attempt_token": token})
        home = self.client.get(reverse("study:home"), {"level": 3})
        self.assertEqual([e.code for e in home.context["exams"]], ["demo"])
        self.assertEqual((home.context["answered_count"], home.context["review_count"]), (1, 1))
        token = self.client.get(self.practice).context["attempt_token"]
        self.client.post(self.practice, {"response": "B", "attempt_token": token})
        latest = Submission.objects.latest("pk")
        self.client.post(reverse("study:grade", args=[latest.pk]), {"assessment": "understood"})
        home = self.client.get(reverse("study:home"))
        self.assertEqual((home.context["answered_count"], home.context["review_count"]), (1, 0))
        self.assertEqual((home.context["accuracy"], home.context["correct_count"], home.context["scored_count"]), (50, 1, 2))
        self.assertContains(home, "2 回中 1 回正解")
        history = self.client.get(reverse("study:history"))
        self.assertEqual(history.context["page_obj"].paginator.count, 2)
        review = self.client.get(reverse("study:history"), {"filter": "review"})
        self.assertEqual(review.context["page_obj"].paginator.count, 0)

    def test_only_search_lists_results_and_only_one_valid_choice_is_accepted(self):
        question = self.question
        exam = reverse("study:exam", args=[self.exam.pk])
        landing = self.client.get(exam)
        self.assertContains(landing, "分野を選んで解く")
        self.assertNotContains(landing, 'class="question-row"')
        self.assertNotContains(landing, question.quiz_prompt)
        self.assertContains(landing, self.topic.name)
        result = self.client.get(exam, {"q": "対象"})
        self.assertEqual(result.context["page_obj"].paginator.count, 1)
        self.assertContains(result, question.quiz_prompt)
        self.assertContains(self.client.get(exam, {"q": "見つからない"}), "一致する問題がありません")
        token = self.client.get(self.practice).context["attempt_token"]
        for invalid in ("", "Z", "任意の記述", ["A", "B"]):
            page = self.client.post(self.practice, {"response": invalid, "attempt_token": token})
            self.assertContains(page, "4つの選択肢から1つ選んでください。")
        self.assertEqual(Submission.objects.count(), 0)
        result = self.client.post(self.practice, {"response": "A", "attempt_token": token}, follow=True)
        self.assertContains(result, "不正解")
        attempt = Submission.objects.get()
        self.assertEqual((attempt.response, attempt.expected_response, attempt.is_correct), ("甲", "乙", False))
        self.client.post(reverse("study:grade", args=[attempt.pk]), {"assessment":"understood"})
        self.assertEqual(self.client.get(reverse("study:home")).context["accuracy"], 0)
        other = Client()
        other.force_login(get_user_model().objects.create_user(username="other-learner"))
        self.assertIsNone(other.get(reverse("study:home")).context["accuracy"])

    def test_topic_practice_stays_in_topic_and_resumes_first_unanswered(self):
        other_topic = Topic.objects.create(exam=self.exam, code="301", name="別分野")
        fields = dict(exam=self.exam, prompt="追加", model_answer="A", quiz_prompt="テスト", option_a="a",
                      option_b="b", option_c="c", option_d="d", correct_option="A")
        other = Question.objects.create(topic=other_topic, **fields)
        last = Question.objects.create(topic=self.topic, **fields)
        entry = reverse("study:topic", args=[self.exam.pk, self.topic.pk])
        first = self.client.get(entry, follow=True)
        self.assertEqual((first.context["position"], first.context["total"], first.context["next_id"]), (1, 2, last.pk))
        self.assertContains(first, reverse("study:question", args=[last.pk])+"?scope=topic")
        self.assertEqual(self.client.get(self.practice).context["next_id"], other.pk)
        result = self.client.post(self.practice+"?scope=topic", {
            "attempt_token": first.context["attempt_token"], "response":"B"}, follow=True)
        self.assertTrue(result.context["by_topic"])
        again = self.client.get(entry, follow=True)
        self.assertEqual((again.context["question"].pk, again.context["position"], again.context["next_id"]), (last.pk, 2, None))
        wrong_exam = Exam.objects.get(code="101")
        self.assertEqual(self.client.get(reverse("study:topic", args=[wrong_exam.pk, self.topic.pk])).status_code, 404)

    def test_historical_response_keeps_original_and_does_not_affect_accuracy(self):
        submission = Submission.objects.create(question=self.question, learner=self.learner,
                                               response="旧回答", assessment="understood")
        home = self.client.get(reverse("study:home"))
        self.assertEqual((home.context["scored_count"], home.context["answered_count"], home.context["accuracy"]), (0, 1, None))
        result = self.client.get(reverse("study:result", args=[submission.pk]))
        self.assertContains(result, "旧回答")
        self.assertContains(result, self.question.prompt)
        self.assertContains(result, self.question.model_answer)

    def test_admin_adds_four_choices_to_a_new_level(self):
        fields = {"exam": self.exam.pk, "topic": self.topic.pk, "quiz_prompt":"だれ？", "option_a":"甲",
                  "option_b":"乙", "option_c":"丙", "option_d":"丁", "correct_option":"C"}
        form = QuestionForm(data=fields)
        self.assertTrue(form.is_valid(), form.errors)
        question = form.save()
        self.assertEqual((question.prompt, question.model_answer), ("だれ？", "丙"))
        self.assertContains(self.client.get(reverse("study:question", args=[question.pk])), 'type="radio"', count=4)
        self.assertIn("option_d", QuestionForm(data={**fields, "option_d":"甲"}).errors)
        self.assertIn("topic", QuestionForm(data={**fields, "topic":Topic.objects.get(code="101").pk}).errors)


class AccountTests(TestCase):
    def setUp(self):
        self.password = token_urlsafe(28)
        self.signup = reverse("study:signup")
        self.login_url = reverse("study:login")
        self.logout_url = reverse("study:logout")

    def register(self, client, name, **kwargs):
        return client.post(self.signup, {
            "username": name, "password1": self.password, "password2": self.password, **kwargs,
        })

    def test_home_requires_login_and_logout_protects_it_again(self):
        home = reverse("study:home")
        requested = home + "?level=2"
        self.assertRedirects(self.client.get(home), self.login_url + "?next=/")
        login_page = self.client.get(requested, follow=True)
        self.assertTemplateUsed(login_page, "study/account_form.html")
        self.assertTemplateNotUsed(login_page, "study/home.html")
        self.assertEqual(login_page.context["next"], requested)
        self.assertEqual(self.client.get(self.signup).status_code, 200)

        get_user_model().objects.create_user(username="home-reader", password=self.password)
        result = self.client.post(self.login_url, {
            "username": "home-reader", "password": self.password, "next": login_page.context["next"],
        }, follow=True)
        self.assertEqual(result.redirect_chain, [(requested, 302)])
        self.assertTemplateUsed(result, "study/home.html")
        self.assertEqual(result.context["selected_level"], 2)
        self.assertIn("no-store", result.headers["Cache-Control"])
        self.assertRedirects(self.client.post(self.logout_url), self.login_url)
        self.assertRedirects(self.client.get(home), self.login_url + "?next=/")

    def test_signup_salts_passwords_and_rejects_external_redirect(self):
        for name, client in (("learner-one", self.client), ("learner-two", Client())):
            result = self.register(client, name, next="https://example.org/redirect")
            self.assertRedirects(result, reverse("study:home"))
            user = get_user_model().objects.get(username=name)
            self.assertEqual(client.session["_auth_user_id"], str(user.pk))
            self.assertTrue(user.check_password(self.password))
            self.assertFalse(user.is_staff)
            self.assertFalse(user.is_superuser)
            self.assertEqual(identify_hasher(user.password).algorithm, "pbkdf2_sha256")
            self.assertNotIn(self.password, user.password)
        encodings = list(get_user_model().objects.values_list("password", flat=True))
        self.assertEqual(len({identify_hasher(p).decode(p)["salt"] for p in encodings}), 2)

    def test_password_validation_duplicate_and_invalid_login(self):
        self.register(self.client, "learner-one")
        other = Client()
        self.assertIn("username", self.register(other, "learner-one").context["form"].errors)
        weak = self.register(other, "learner-two", password1="123", password2="123")
        self.assertIn("password2", weak.context["form"].errors)
        mismatch = self.register(other, "learner-two", password2=token_urlsafe(23))
        self.assertIn("password2", mismatch.context["form"].errors)
        self.assertEqual(get_user_model().objects.count(), 1)
        failed = other.post(self.login_url, {"username": "learner-one", "password": token_urlsafe(25)})
        self.assertTrue(failed.context["form"].non_field_errors())
        self.assertNotIn("_auth_user_id", other.session)

    def test_links_guest_history_on_both_signup_and_login_and_isolates_accounts(self):
        question = Question.objects.filter(exam__code="101").first()
        practice = reverse("study:question", args=[question.pk])

        def guest_attempt(client):
            token = client.get(practice).context["attempt_token"]
            return client.post(practice, {"action": "reveal", "attempt_token": token}).url

        first = guest_attempt(self.client)
        self.assertRedirects(self.register(self.client, "reader", next=first), first)
        user = get_user_model().objects.get(username="reader")
        self.assertEqual(Submission.objects.filter(learner=user, guest_id__isnull=True).count(), 1)
        self.assertNotIn("study_guest_id", self.client.session)
        self.assertEqual(self.client.get(self.logout_url).status_code, 405)
        self.client.post(self.logout_url)
        self.assertEqual(self.client.get(first).status_code, 404)

        second_browser = Client()
        second = guest_attempt(second_browser)
        self.assertRedirects(second_browser.post(self.login_url, {
            "username": user.username, "password": self.password, "next": second,
        }), second)
        self.assertEqual(second_browser.get(first).status_code, 200)
        self.assertEqual(Submission.objects.filter(learner=user, guest_id__isnull=True).count(), 2)
        self.assertEqual(second_browser.get(reverse("study:home")).context["scored_count"], 2)
        self.register(self.client, "another-reader")
        self.assertEqual(self.client.get(second).status_code, 404)
        self.assertEqual(self.client.get(reverse("study:history")).context["page_obj"].paginator.count, 0)

    def test_account_posts_require_csrf_tokens(self):
        browser = Client(enforce_csrf_checks=True)
        form = browser.get(self.signup)
        self.assertContains(form, "csrfmiddlewaretoken")
        self.assertEqual(self.register(browser, "protected").status_code, 403)
        self.assertEqual(browser.post(self.login_url, {}).status_code, 403)
        registered = self.register(browser, "protected", csrfmiddlewaretoken=browser.cookies["csrftoken"].value)
        self.assertEqual(registered.status_code, 302)
        self.assertEqual(browser.post(self.logout_url).status_code, 403)
        self.assertEqual(browser.post(self.logout_url, {"csrfmiddlewaretoken": browser.cookies["csrftoken"].value}).status_code, 302)


class ExternalCatalogTests(TestCase):
    def test_full_bank_has_four_distinct_options_and_a_topic_in_the_correct_exam(self):
        for code, count, topics in (("101", 712, 4), ("102", 509, 6), ("201", 235, 7), ("202", 144, 6)):
            exam = Exam.objects.get(code=code)
            self.assertEqual(exam.topics.count(), topics)
            questions = list(exam.questions.select_related("topic"))
            self.assertEqual(len(questions), count)
            for question in questions:
                self.assertEqual(question.topic.exam_id, exam.pk)
                self.assertEqual(question.topic.code, question.objective.split(".")[0])
                self.assertEqual(len(set(question.options.values())), 4)
                self.assertIn(question.correct_option, question.options)
                self.assertTrue(question.quiz_prompt and all(question.options.values()))

    def test_all_bundled_questions_are_in_the_right_exam(self):
        self.client.force_login(get_user_model().objects.create_user(username="catalog-reader"))
        exams = self.client.get(reverse("study:home")).context["exams"]
        order = [(exam.level.number, exam.code) for exam in exams]
        self.assertEqual(order, sorted(order))
        directory = Path(__file__).with_name("migrations") / "external_bank_v1"
        for code in ("101", "102", "201", "202"):
            rows = json.loads((directory / f"{code}.json").read_text(encoding="utf-8"))
            questions = Question.objects.filter(exam__code=code, source_key__in=[row["key"] for row in rows])
            by_key = {q.source_key: q for q in questions.select_related("source")}
            self.assertEqual(len(rows), len(by_key))
            for row in rows:
                q = by_key[row["key"]]
                self.assertEqual((q.objective, q.content, q.model_answer, q.explanation),
                                 (row["objective"], row["prompt"], row["answer"], row["explanation"]))
                self.assertEqual((q.source.slug, q.source_url, q.source_layout), (row["source"], row["url"], row["layout"]))

    def test_attribution_and_source_filter_for_both_formats(self):
        for source, code in (("lpi", "101"), ("journey", "202")):
            exam = Exam.objects.get(code=code)
            questions = exam.questions.filter(source__slug=source).order_by("pk")
            page = self.client.get(reverse("study:exam", args=[exam.pk]), {"source": source})
            self.assertEqual(page.context["page_obj"].paginator.count, questions.count())
            question = questions.first()
            self.assertEqual(page.context["page_obj"][0].pk, question.pk)
            url = reverse("study:question", args=[question.pk])
            practice = self.client.get(url)
            self.assertContains(practice, question.source.license_name)
            self.assertContains(practice, question.source_url)
            self.assertEqual(len(practice.context["choices"]), 4)
            self.assertNotContains(practice, 'class="response-box model-response"')
            result = self.client.post(url, {"attempt_token": practice.context["attempt_token"], "action": "reveal"}, follow=True)
            self.assertContains(result, question.source.license_url)
            self.assertContains(result, 'class="response-box model-response"')
            if source == "lpi":
                self.assertContains(practice, 'class="lesson-excerpt exercise-stem"')
