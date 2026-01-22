from django.db import models

class FuelStation(models.Model):
    opis_id = models.IntegerField(unique=True, help_text="OPIS Truckstop ID")
    truckstop_name = models.CharField(max_length=255)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=20) # 2 chars usually, but safety margin
    rack_id = models.IntegerField()
    retail_price = models.DecimalField(max_digits=10, decimal_places=6) # Prices like 3.00733333
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    def __str__(self):
        return f"{self.truckstop_name} ({self.city}, {self.state})"
