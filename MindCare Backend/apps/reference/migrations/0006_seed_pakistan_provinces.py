"""Seed Pakistan's provinces and territories, and give the seeded cities their
province and approximate centre (data/pakistan_provinces.json). Cities added
later are placed by an admin in Django admin."""

import json
from pathlib import Path

from django.db import migrations

DATA = Path(__file__).resolve().parent.parent / "data" / "pakistan_provinces.json"


def seed(apps, schema_editor):
    Country = apps.get_model("reference", "Country")
    City = apps.get_model("reference", "City")
    Province = apps.get_model("reference", "Province")
    data = json.loads(DATA.read_text(encoding="utf-8"))
    country = Country.objects.get(code=data["country"])
    for row in data["provinces"]:
        province, _ = Province.objects.get_or_create(
            country=country, code=row["code"], defaults={"name": row["name"]}
        )
        for city in row["cities"]:
            City.objects.filter(country=country, name__iexact=city["name"]).update(
                province=province,
                latitude=city["latitude"],
                longitude=city["longitude"],
            )


def unseed(apps, schema_editor):
    City = apps.get_model("reference", "City")
    Province = apps.get_model("reference", "Province")
    City.objects.update(province=None, latitude=None, longitude=None)
    Province.objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("reference", "0005_province_city_location")]
    operations = [migrations.RunPython(seed, unseed)]
