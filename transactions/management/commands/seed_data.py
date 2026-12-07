from django.core.management.base import BaseCommand

from transactions.models import Category, CategoryRule, TransactionSource

# (name, Bootstrap icon, chart colour)
CATEGORIES = [
    ("Food", "bi-cup-hot", "#f97316"),
    ("Groceries", "bi-basket", "#22c55e"),
    ("Shopping", "bi-bag", "#a855f7"),
    ("Travel", "bi-airplane", "#38bdf8"),
    ("Entertainment", "bi-film", "#ec4899"),
    ("Bills", "bi-receipt", "#eab308"),
    ("Healthcare", "bi-heart-pulse", "#ef4444"),
    ("Education", "bi-mortarboard", "#6366f1"),
    ("Transfers", "bi-arrow-left-right", "#94a3b8"),
    ("Other", "bi-three-dots", "#64748b"),
]

SOURCES = [
    ("gpay", "Google Pay"),
    ("phonepe", "PhonePe"),
    ("paytm", "Paytm"),
    ("bank", "Bank Statement"),
]

# Starter keyword rules. Users can add their own later.
RULES = {
    "Food": ["swiggy", "zomato", "restaurant", "cafe", "dominos", "mcdonald",
             "kfc", "pizza", "starbucks", "biryani", "bakery"],
    "Groceries": ["bigbasket", "blinkit", "zepto", "dmart", "grocery",
                  "supermarket", "instamart", "reliance fresh"],
    "Shopping": ["amazon", "flipkart", "myntra", "ajio", "meesho", "nykaa", "decathlon"],
    "Travel": ["uber", "ola", "rapido", "irctc", "redbus", "makemytrip",
               "indigo", "petrol", "fuel", "metro"],
    "Entertainment": ["netflix", "spotify", "bookmyshow", "hotstar", "youtube",
                      "pvr", "inox", "prime video"],
    "Bills": ["electricity", "tneb", "tangedco", "airtel", "jio", "vodafone",
              "recharge", "broadband", "lpg", "insurance", "house rent"],
    "Healthcare": ["apollo", "pharmacy", "medplus", "hospital", "clinic",
                   "1mg", "pharmeasy", "diagnostic"],
    "Education": ["udemy", "coursera", "school", "college", "tuition",
                  "byjus", "unacademy", "exam fee"],
    "Transfers": ["transfer", "neft", "imps", "sent to"],
}


class Command(BaseCommand):
    help = "Creates the default categories, UPI sources and starter category rules."

    def handle(self, *args, **options):
        for name, icon, color in CATEGORIES:
            Category.objects.update_or_create(
                name=name, defaults={"icon": icon, "color": color}
            )

        for code, name in SOURCES:
            TransactionSource.objects.update_or_create(code=code, defaults={"name": name})

        for category_name, keywords in RULES.items():
            category = Category.objects.get(name=category_name)
            for keyword in keywords:
                CategoryRule.objects.get_or_create(
                    user=None, keyword=keyword, defaults={"category": category}
                )

        self.stdout.write(self.style.SUCCESS(
            f"Seed complete: {Category.objects.count()} categories, "
            f"{TransactionSource.objects.count()} sources, "
            f"{CategoryRule.objects.count()} rules."
        ))