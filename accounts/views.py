from django.contrib import messages
from django.contrib.auth import login
from django.shortcuts import redirect, render

from .forms import SignUpForm


def signup(request):
    if request.user.is_authenticated:
        return redirect("overview")

    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()          # also creates the UserProfile (signal from Stage 1)
            login(request, user)
            messages.success(request, "Welcome to UPI Spend Copilot! Your account is ready.")
            return redirect("overview")
    else:
        form = SignUpForm()

    return render(request, "accounts/signup.html", {"form": form})