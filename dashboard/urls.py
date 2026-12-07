from django.urls import path

from . import views

urlpatterns = [
    path("", views.overview, name="overview"),
    path(
        "transactions/",
        views.placeholder,
        {
            "title": "Transactions",
            "icon": "bi-list-ul",
            "stage": "Stages 4-7",
            "description": "Upload Google Pay, PhonePe, Paytm and bank CSV files, review duplicates and browse your consolidated history.",
        },
        name="transactions",
    ),
    path(
        "detective/",
        views.placeholder,
        {
            "title": "Financial Detective",
            "icon": "bi-binoculars",
            "stage": "Stage 9",
            "description": "An agent that investigates unusual spending, spikes, repeated payments and subscriptions, and shows the evidence.",
        },
        name="detective",
    ),
    path(
        "copilot/",
        views.placeholder,
        {
            "title": "AI Copilot",
            "icon": "bi-stars",
            "stage": "Stage 13",
            "description": "Chat with your finances. Answers are calculated from your real transaction data.",
        },
        name="copilot",
    ),
    path(
        "budget/",
        views.placeholder,
        {
            "title": "Budget Planner",
            "icon": "bi-wallet2",
            "stage": "Stage 8",
            "description": "Set monthly and category budgets, track utilisation and get alerts.",
        },
        name="budget_planner",
    ),
    path(
        "simulator/",
        views.placeholder,
        {
            "title": "What-if Simulator",
            "icon": "bi-sliders",
            "stage": "Stage 14",
            "description": "Try hypothetical category budgets and see how your planned spending would change.",
        },
        name="simulator",
    ),
    path(
        "agent-activity/",
        views.placeholder,
        {
            "title": "Agent Activity",
            "icon": "bi-diagram-3",
            "stage": "Stage 11",
            "description": "See which agents ran for each request, what each one did and whether the results were verified.",
        },
        name="agent_activity",
    ),
    path(
        "reminders/",
        views.placeholder,
        {
            "title": "Reminders",
            "icon": "bi-bell",
            "stage": "Stage 15",
            "description": "Track bills, subscriptions and rent, with upcoming and overdue views.",
        },
        name="reminders",
    ),
    path(
        "settings/",
        views.placeholder,
        {
            "title": "Settings",
            "icon": "bi-gear",
            "stage": "Stage 16",
            "description": "Profile, monthly income, demo mode and category rules.",
        },
        name="settings_page",
    ),
]