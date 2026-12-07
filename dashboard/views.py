from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import render
from django.utils import timezone

from transactions.models import Transaction


@login_required
def overview(request):
    """Overview page. Every number comes from the database, for THIS user only."""
    today = timezone.localdate()
    month_start = today.replace(day=1)
    # 1st day of the NEXT month (adding 32 days to the 1st always lands in next month).
    next_month_start = (month_start + timedelta(days=32)).replace(day=1)

    user_txns = Transaction.objects.filter(user=request.user)
    # Bounded on both sides so future-dated rows are not counted as "this month".
    month_txns = user_txns.filter(
        timestamp__date__gte=month_start, timestamp__date__lt=next_month_start
    )

    # .spending() and .income() are the central rules we defined in Stage 1
    # (they skip failed payments and confirmed duplicates).
    total_spending = month_txns.spending().aggregate(t=Sum("amount"))["t"] or Decimal("0")
    total_income = month_txns.income().aggregate(t=Sum("amount"))["t"] or Decimal("0")

    context = {
        "month_label": today.strftime("%B %Y"),
        "total_spending": total_spending,
        "total_income": total_income,
        "transaction_count": user_txns.count(),
        "recent_transactions": user_txns.select_related("category", "source")[:5],
    }
    return render(request, "dashboard/overview.html", context)


@login_required
def placeholder(request, title, icon, stage, description):
    """A temporary page for features we haven't built yet."""
    context = {"title": title, "icon": icon, "stage": stage, "description": description}
    return render(request, "dashboard/placeholder.html", context)