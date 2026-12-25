"""Adds the starting list of interests. Add more any time in /admin."""
from django.db import migrations

INTERESTS = [
    ("Travel", "✈️"), ("Music", "🎵"), ("Movies", "🎬"), ("Reading", "📚"), ("Cooking", "🍳"),
    ("Foodie", "🍜"), ("Coffee", "☕"), ("Fitness", "💪"), ("Yoga", "🧘"), ("Running", "🏃"),
    ("Hiking", "🥾"), ("Cricket", "🏏"), ("Football", "⚽"), ("Badminton", "🏸"), ("Swimming", "🏊"),
    ("Gaming", "🎮"), ("Photography", "📷"), ("Art", "🎨"), ("Dancing", "💃"), ("Singing", "🎤"),
    ("Writing", "✍️"), ("Tech", "💻"), ("Startups", "🚀"), ("Fashion", "👗"), ("Pets", "🐶"),
    ("Gardening", "🌱"), ("Volunteering", "🤝"), ("Meditation", "🕉️"), ("Road trips", "🚗"),
    ("Beaches", "🏖️"), ("Mountains", "🏔️"), ("Board games", "🎲"), ("Stand-up comedy", "😂"),
    ("Anime", "🍥"), ("Podcasts", "🎧"), ("Concerts", "🎸"), ("Theatre", "🎭"), ("Cycling", "🚴"),
    ("Spirituality", "✨"), ("Languages", "🗣️"),
]


def add_interests(apps, schema_editor):
    Interest = apps.get_model("profiles", "Interest")
    for name, emoji in INTERESTS:
        Interest.objects.get_or_create(name=name, defaults={"emoji": emoji})


def remove_interests(apps, schema_editor):
    Interest = apps.get_model("profiles", "Interest")
    Interest.objects.filter(name__in=[name for name, _ in INTERESTS]).delete()


class Migration(migrations.Migration):
    dependencies = [("profiles", "0001_initial")]

    operations = [migrations.RunPython(add_interests, remove_interests)]
