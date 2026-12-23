from django.db import models

class District(models.Model):
    name = models.CharField(max_length=120, unique=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

class PoliceStation(models.Model):
    district = models.ForeignKey(District, on_delete=models.PROTECT, related_name="police_stations")
    name = models.CharField(max_length=150)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["district", "name"], name="uniq_station_per_district")]

    def __str__(self):
        return f"{self.name} ({self.district.name})"
