"""Distance helpers for 'people near me' (no extra libraries or PostGIS needed)."""
import math
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import F, FloatField, Value
from django.db.models.functions import ACos, Cos, Greatest, Least, Radians, Sin

EARTH_RADIUS_KM = 6371.0


def round_coordinate(value) -> Decimal:
    """Keep 3 decimals (about 100 m), so the exact home address is never stored."""
    return Decimal(str(value)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def bounding_box(lat: float, lng: float, radius_km: float):
    """A square around the point, so the database can skip far-away rows quickly."""
    lat_delta = radius_km / 111.0
    lng_delta = radius_km / (111.0 * max(math.cos(math.radians(lat)), 0.01))
    return lat - lat_delta, lat + lat_delta, lng - lng_delta, lng + lng_delta


def distance_km_expression(lat: float, lng: float):
    """
    Great-circle distance (in km) from (lat, lng) to each row's latitude/longitude,
    calculated inside PostgreSQL so results can be filtered and sorted by it.
    """
    lat_r = Radians(Value(lat, output_field=FloatField()))
    lng_r = Radians(Value(lng, output_field=FloatField()))
    row_lat = Radians(F("latitude"), output_field=FloatField())
    row_lng = Radians(F("longitude"), output_field=FloatField())
    cos_angle = Cos(lat_r) * Cos(row_lat) * Cos(row_lng - lng_r) + Sin(lat_r) * Sin(row_lat)
    # Rounding errors can push the value just past 1, which ACos can't handle.
    clamped = Least(Greatest(cos_angle, Value(-1.0)), Value(1.0))
    return Value(EARTH_RADIUS_KM) * ACos(clamped, output_field=FloatField())


def friendly_distance(km: float) -> int:
    """What other users see: whole kilometres, never less than 1."""
    return max(1, math.ceil(km))
