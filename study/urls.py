from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views
from .accounts import SignUpView


app_name = "study"
urlpatterns = [
    path("", views.home, name="home"),
    path("accounts/signup/", SignUpView.as_view(), name="signup"),
    path("accounts/login/", LoginView.as_view(
        template_name="study/account_form.html", next_page="study:home",
        redirect_authenticated_user=True,
    ), name="login"),
    path("accounts/logout/", LogoutView.as_view(next_page="study:login"), name="logout"),
    path("exams/<int:pk>/", views.exam_detail, name="exam"),
    path("exams/<int:pk>/topics/<int:topic_pk>/", views.topic_practice, name="topic"),
    path("questions/<int:pk>/", views.practice, name="question"),
    path("random/", views.random_question, name="random"),
    path("attempts/<int:pk>/", views.result, name="result"),
    path("attempts/<int:pk>/grade/", views.grade, name="grade"),
    path("history/", views.history, name="history"),
]
