import requests
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut

class RouteService:
    def __init__(self):
        self.geolocator = Nominatim(user_agent="fuel_route_planner_antigravity_assignment")
        self.osrm_base_url = "http://router.project-osrm.org/route/v1/driving"

    def get_coordinates(self, location_name):
        """Geocode a location name to (lat, lon)."""
        try:
            location = self.geolocator.geocode(location_name, timeout=10)
            if location:
                return (location.latitude, location.longitude)
        except GeocoderTimedOut:
            return None
        return None

    def get_route(self, start_coords, end_coords):
        """
        Fetch route from OSRM.
        start_coords: (lat, lon)
        end_coords: (lat, lon)
        Returns: {
            'distance_miles': float,
            'duration_minutes': float,
            'geometry': str (polyline) or dict (geojson),
            'steps': list of coordinates
        }
        """
        # OSRM expects lon,lat
        start_str = f"{start_coords[1]},{start_coords[0]}"
        end_str = f"{end_coords[1]},{end_coords[0]}"
        
        url = f"{self.osrm_base_url}/{start_str};{end_str}?overview=full&geometries=geojson"
        
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if data['code'] == 'Ok':
                    route = data['routes'][0]
                    # Distance in meters, duration in seconds
                    distance_miles = route['distance'] * 0.000621371
                    duration_minutes = route['duration'] / 60
                    geometry = route['geometry'] # GeoJSON {type: LineString, coordinates: [[lon,lat], ...]}
                    
                    return {
                        'distance_miles': distance_miles,
                        'duration_minutes': duration_minutes,
                        'geometry': geometry,
                        'coordinates': geometry['coordinates'] # List of [lon, lat]
                    }
        except Exception as e:
            print(f"Error fetching route: {e}")
            
        return None
