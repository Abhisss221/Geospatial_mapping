import csv
import time
import os
from django.core.management.base import BaseCommand
from api.models import FuelStation
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut, GeocoderServiceError

class Command(BaseCommand):
    help = 'Load fuel stations from CSV and geocode them'

    def handle(self, *args, **kwargs):
        file_path = r'd:\antigravity_project\fuel_prices.csv'
        geolocator = Nominatim(user_agent="fuel_route_planner_antigravity_assignment")
        
        # Check if file exists
        if not os.path.exists(file_path):
            self.stdout.write(self.style.ERROR(f'File not found: {file_path}'))
            return

        with open(file_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            total_rows = 0
            processed = 0
            geocoded = 0
            
            # Count rows roughly or just iterate
            rows = list(reader)
            total_rows = len(rows)
            self.stdout.write(f"Found {total_rows} records.")

            for row in rows:
                try:
                    opis_id = int(row['OPIS Truckstop ID'])
                    
                    # Check if exists
                    if FuelStation.objects.filter(opis_id=opis_id).exists():
                        self.stdout.write(f"Skipping {opis_id} - already exists")
                        continue

                    # Geocode
                    address_str = f"{row['Address']}, {row['City']}, {row['State']}, USA"
                    lat = None
                    lon = None
                    
                    try:
                        location = geolocator.geocode(address_str, timeout=10)
                        if location:
                            lat = location.latitude
                            lon = location.longitude
                            geocoded += 1
                            self.stdout.write(self.style.SUCCESS(f"Geocoded: {address_str} -> {lat}, {lon}"))
                        else:
                            self.stdout.write(self.style.WARNING(f"Could not geocode: {address_str}"))
                        
                        # Rate limiting
                        time.sleep(1.1) 
                        
                    except (GeocoderTimedOut, GeocoderServiceError) as e:
                        self.stdout.write(self.style.ERROR(f"Geocoding error for {address_str}: {e}"))
                        time.sleep(2) # Backoff

                    # Create
                    FuelStation.objects.create(
                        opis_id=opis_id,
                        truckstop_name=row['Truckstop Name'],
                        address=row['Address'],
                        city=row['City'],
                        state=row['State'],
                        rack_id=int(row['Rack ID']),
                        retail_price=float(row['Retail Price']),
                        latitude=lat,
                        longitude=lon
                    )
                    processed += 1
                    
                    if processed % 10 == 0:
                        self.stdout.write(f"Processed {processed}/{total_rows}")
                        
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f"Error processing row {row}: {e}"))

        self.stdout.write(self.style.SUCCESS(f'Successfully processed {processed} stations. Geocoded: {geocoded}'))
