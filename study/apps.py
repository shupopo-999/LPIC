from django.apps import AppConfig


class StudyConfig(AppConfig):
    name = "study"
    verbose_name = "LPIC 学習"

    def ready(self):
        from django.contrib.auth.signals import user_logged_in

        from .accounts import claim_guest_history

        user_logged_in.connect(claim_guest_history, dispatch_uid="study.claim_guest_history")
