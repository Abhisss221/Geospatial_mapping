import csv
import time
import os
import json
from django.core.management.base import BaseCommand
from api.models import FuelStation
from geopy.geocoders import Nominatim, ArcGIS
from geopy.exc import GeocoderTimedOut, GeocoderServiceError

class Command(BaseCommand):
    help = 'Load fuel stations from CSV and geocode using City-level deduplication'

    def handle(self, *args, **kwargs):
        file_path = r'd:\antigravity_project\fuel_prices.csv'
        cache_file = r'd:\antigravity_project\city_cache.json'
        
        geolocator = ArcGIS(user_agent="fuel_route_planner_antigravity_assignment_v2")
        
        if not os.path.exists(file_path):
            self.stdout.write(self.style.ERROR(f'File not found: {file_path}'))
            return

        # Load Cache
        city_cache = {}
        if os.path.exists(cache_file):
            with open(cache_file, 'r') as f:
                try:
                    city_cache = json.load(f)
                    self.stdout.write(f"Loaded {len(city_cache)} cities from cache.")
                except:
                    pass

        with open(file_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            total_rows = len(rows)
            self.stdout.write(f"Found {total_rows} records.")

            # Step 1: Identify Unique Cities
            unique_cities = set()
            for row in rows:
                key = f"{row['City']}, {row['State']}"
                unique_cities.add(key)
            
            self.stdout.write(f"Unique Cities: {len(unique_cities)} (vs {total_rows} stations)")
            
            # Step 2: Geocode Unique Cities
            cities_to_geocode = [c for c in unique_cities if c not in city_cache]
            self.stdout.write(f"Cities needing geocoding: {len(cities_to_geocode)}")
            
            # Limit for demo purposes? The user needs it "fully efficient" which implies coverage.
            # I will try to process as many as possible given the constraint.
            # If I run for 5 minutes, I can get ~300 cities.
            # For the immediate response, I will process ALL. 
            # BUT I will add a "quick interrupt" save.
            
            processed_cities = 0
            try:
                for city_key in cities_to_geocode:
                    # Construct search query
                    query = f"{city_key}, USA"
                    try:
                        location = geolocator.geocode(query, timeout=10)
                        if location:
                            city_cache[city_key] = (location.latitude, location.longitude)
                            self.stdout.write(f"Geocoded: {city_key} -> {location.latitude:.4f}, {location.longitude:.4f}")
                        else:
                            self.stdout.write(self.style.WARNING(f"Not found: {city_key}"))
                            city_cache[city_key] = None # Mark as failed to avoid retry
                        
                        time.sleep(0.1)
                        processed_cities += 1
                        
                        # Save cache periodically
                        if processed_cities % 10 == 0:
                            with open(cache_file, 'w') as f:
                                json.dump(city_cache, f)

                    except Exception as e:
                        self.stdout.write(self.style.ERROR(f"Error {city_key}: {e}"))
                        time.sleep(2)
            except KeyboardInterrupt:
                self.stdout.write("Interrupted! Saving cache...")
            finally:
                 with open(cache_file, 'w') as f:
                        json.dump(city_cache, f)

            # Step 3: Insert Stations Using Cache
            self.stdout.write("Inserting stations...")
            new_stations = 0
            
            # Bulk Create prep? No, simple loop checking existence
            existing_ids = set(FuelStation.objects.values_list('opis_id', flat=True))
            
            to_create = []
            seen_opis_ids = set()
            
            for row in rows:
                opis_id = int(row['OPIS Truckstop ID'])
                
                # Check DB existence
                if opis_id in existing_ids:
                    continue
                # Check current batch existence
                if opis_id in seen_opis_ids:
                     continue
                
                seen_opis_ids.add(opis_id)
                    
                city_key = f"{row['City']}, {row['State']}"
                coords = city_cache.get(city_key)
                
                lat = coords[0] if coords else None
                lon = coords[1] if coords else None
                
                # If lat/lon is None, should we skip?
                # Optimization logic needs lat/lon. If None, it's useless for routing.
                # We'll save it anyway for completeness but optimization will filter it out.
                
                to_create.append(FuelStation(
                    opis_id=opis_id,
                    truckstop_name=row['Truckstop Name'],
                    address=row['Address'],
                    city=row['City'],
                    state=row['State'],
                    rack_id=int(row['Rack ID']),
                    retail_price=float(row['Retail Price']),
                    latitude=lat,
                    longitude=lon
                ))
            
            if to_create:
                FuelStation.objects.bulk_create(to_create)
                self.stdout.write(self.style.SUCCESS(f"Created {len(to_create)} stations."))
            else:
                self.stdout.write("No new stations to create.")
