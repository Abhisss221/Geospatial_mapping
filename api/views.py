from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from api.models import FuelStation
from api.services.routing import RouteService
from api.services.optimization import FuelOptimizationService

class RoutePlanView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        start_loc = request.data.get('start')
        end_loc = request.data.get('end')
        
        if not start_loc or not end_loc:
            return Response({'error': 'Start and End locations are required.'}, status=status.HTTP_400_BAD_REQUEST)
        
        route_service = RouteService()
        
        # Geocode
        start_coords = route_service.get_coordinates(start_loc)
        end_coords = route_service.get_coordinates(end_loc)
        
        if not start_coords or not end_coords:
            return Response({'error': 'Could not find coordinates for one or both locations.'}, status=status.HTTP_400_BAD_REQUEST)
            
        # Get Route
        route_data = route_service.get_route(start_coords, end_coords)
        if not route_data:
            return Response({'error': 'Could not fetch route.'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
        # Optimization
        # Retrieve ALL stations for now (since we have ~50 geocoded in current test, or 8000 in prod).
        # In prod, we should filter by bounding box of route.
        # route_data['geometry'] contains bbox? No, but OSRM response often does or we can compute.
        # For simplicity in this assignment, fetch all valid stations.
        all_stations = FuelStation.objects.filter(latitude__isnull=False, longitude__isnull=False)
        
        optimizer = FuelOptimizationService(
            fuel_stations=all_stations,
            route_coordinates=route_data['coordinates'],
            total_distance_miles=route_data['distance_miles']
        )
        
        plan = optimizer.optimize()
        
        response_data = {
            'route': route_data['geometry'], # GeoJSON
            'total_distance_miles': round(route_data['distance_miles'], 2),
            'total_duration_minutes': round(route_data['duration_minutes'], 2),
            'stops': plan['stops'],
            'total_fuel_cost': plan['total_cost']
        }
        
        return Response(response_data)
