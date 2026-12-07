# UPI Spend Copilot

A Django app that consolidates UPI spending (Google Pay, PhonePe, Paytm, bank statements)
into one dashboard. Current state: accounts (signup / login / logout), the data models,
the Overview dashboard and placeholder pages for the features planned in later stages.

## Run it locally

```bash
python -m venv venv
venv\Scripts\activate          # Windows   (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data      # default categories, UPI sources and category rules
python manage.py createsuperuser   # optional, for /admin/
python manage.py runserver
```

Open http://127.0.0.1:8000/ and sign up.

## Run the tests

```bash
python manage.py test
```

## Optional environment variables

| Variable | Default | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY` | the original development key | Set your own before deploying |
| `DJANGO_DEBUG` | `True` | Set to `False` when deploying |
| `DJANGO_ALLOWED_HOSTS` | empty | Comma-separated host names when `DEBUG` is off |

The Bootstrap CSS/JS and Bootstrap Icons are loaded from the jsDelivr CDN, so the pages
need an internet connection to look right.
