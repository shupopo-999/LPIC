from django.contrib.auth import get_user_model, login
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.views import RedirectURLMixin
from django.db import IntegrityError, transaction
from django.http import HttpResponseRedirect
from django.shortcuts import redirect
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.generic.edit import FormView

from .models import Submission


def claim_guest_history(request, user, **kwargs):
    guest_id = request.session.get("study_guest_id")
    if guest_id:
        Submission.objects.filter(guest_id=guest_id, learner__isnull=True).update(
            guest_id=None, learner=user,
        )
        del request.session["study_guest_id"]
        request.session.set_expiry(None)


@method_decorator(sensitive_post_parameters("password1", "password2"), name="dispatch")
@method_decorator(never_cache, name="dispatch")
class SignUpView(RedirectURLMixin, FormView):
    template_name = "study/account_form.html"
    form_class = UserCreationForm
    next_page = "study:home"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("study:home")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        return super().get_context_data(signup=True, next=self.get_redirect_url(), **kwargs)

    def form_valid(self, form):
        try:
            with transaction.atomic():
                user = form.save()
                login(self.request, user)
        except IntegrityError:
            if not get_user_model().objects.filter(username=form.cleaned_data["username"]).exists():
                raise
            form.add_error("username", "このユーザー名は既に使用されています。")
            return self.form_invalid(form)
        return HttpResponseRedirect(self.get_success_url())
