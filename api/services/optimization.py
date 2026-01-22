import math
from geopy.distance import geodesic

class FuelOptimizationService:
    def __init__(self, fuel_stations, route_coordinates, total_distance_miles):
        """
        fuel_stations: QuerySet or list of FuelStation objects
        route_coordinates: List of [lon, lat] from OSRM
        total_distance_miles: float
        """
        self.stations = fuel_stations
        self.route_coords = route_coordinates # [lon, lat]
        self.total_dist = total_distance_miles
        # Vehicle Specs
        self.range_miles = 500.0
        self.mpg = 10.0
        self.tank_capacity = self.range_miles / self.mpg # 50 gallons

    def optimize(self):
        """
        Returns:
        {
            'stops': [ {station, fuel_added, cost, lat, lon}, ... ],
            'total_cost': float
        }
        """
        # 1. Map stations to distance along route
        # This is expensive if we do it for all stations. 
        # Assume stations passed are already spatially filtered (e.g. bounding box).
        
        # Simplify route to a set of points for distance projection
        # Or just calculate distance from Start for each station?
        # Route is not a straight line.
        # Approximation: Distance along route ~= Distance from Start (as key)?
        # No, that fails for U-turns.
        # Better: Snap station to nearest point on route, index that point, calculate cumulative distance.
        
        route_points = [(lat, lon) for lon, lat in self.route_coords]
        
        # Calculate cumulative distance for each point in route
        cum_dist = [0.0]
        for i in range(1, len(route_points)):
            d = geodesic(route_points[i-1], route_points[i]).miles
            cum_dist.append(cum_dist[-1] + d)
            
        total_route_len = cum_dist[-1]
        
        # Process stations
        candidate_stops = []
        for station in self.stations:
            if station.latitude is None or station.longitude is None:
                continue
            
            # Find nearest point on route
            # Optimization: check only points within rough euclidean distance?
            # For 8000 stations * 1000 route points = 8M pairs. Too slow.
            # We assume Input `fuel_stations` is ALREADY filtered to be near route.
            # Even so, we need 'distance from start' for the station.
            
            # Fast approximation: Find index of nearest route point
            s_loc = (station.latitude, station.longitude)
            
            # Iterate route points to find min dist
            # This is O(N*M). M~500, N~100 (filtered). 50k ops. Fast enough.
            min_d_to_route = float('inf')
            nearest_idx = -1
            
            for i, pt in enumerate(route_points):
                d = geodesic(s_loc, pt).miles # slightly slow but accurate
                if d < min_d_to_route:
                    min_d_to_route = d
                    nearest_idx = i
            
            if min_d_to_route <= 10.0: # Only consider if within 10 miles of route
                dist_from_start = cum_dist[nearest_idx]
                candidate_stops.append({
                    'station': station,
                    'dist_from_start': dist_from_start,
                    'price': float(station.retail_price),
                    'lat': station.latitude,
                    'lon': station.longitude
                })
        
        # Sort by distance from start
        candidate_stops.sort(key=lambda x: x['dist_from_start'])
        
        # Add Start (0) and End (Total)
        # Start is not a fuel station, but a location.
        # We start with FULL TANK.
        
        current_fuel = self.tank_capacity # 50 gallons
        current_dist = 0.0
        total_cost = 0.0
        stops_plan = []
        
        # Greedy Algorithm
        # We are at `current_dist`.
        # We look reachable stations.
        
        idx = 0
        while current_dist + self.range_miles < total_route_len:
            # We cannot reach destination. Must refuel.
            
            # Identify reachable candidates
            reachable = []
            max_reach = current_dist + self.range_miles
            
            start_search_idx = idx
            while start_search_idx < len(candidate_stops) and candidate_stops[start_search_idx]['dist_from_start'] <= current_dist:
                start_search_idx += 1 # Skip stations behind us
                
            # Look ahead
            best_stop = None
            
            # Strategy:
            # 1. Can we reach a CHEAPER station than where we are?
            #    (If we are at START, "current price" is effectively infinity or we just need to go to best reachable).
            
            # Simple Greedy Logic modified:
            # Find the minimum price station in reachable range.
            
            candidates = []
            for i in range(start_search_idx, len(candidate_stops)):
                s = candidate_stops[i]
                if s['dist_from_start'] > max_reach:
                    break
                candidates.append((i, s))
                
            if not candidates:
                 # No stations in range! Stranded.
                 # Return error or partial path.
                 return {'error': 'No fuel stations within range!', 'stops': stops_plan, 'total_cost': total_cost}
            
            # Find min price in candidates
            min_price = float('inf')
            target_candidate = None
            target_idx = -1
            
            for i, s in candidates:
                if s['price'] < min_price:
                    min_price = s['price']
                    target_candidate = s
                    target_idx = i
            
            # Move to target
            dist_traveled = target_candidate['dist_from_start'] - current_dist
            fuel_consumed = dist_traveled / self.mpg
            current_fuel -= fuel_consumed
            current_dist = target_candidate['dist_from_start']
            idx = target_idx
            
            # Refuel Logic at Target
            # Decide how much to buy.
            # Look for next cheaper station reachable from Target (with full tank).
            # If exists: fill enough to reach it.
            # If not exists: fill full.
            
            # Check for cheaper reachable
            has_cheaper_ahead = False
            next_cheaper_dist = -1
            
            # Look ahead from Target with FULL range
            curr_price = target_candidate['price']
            max_reach_from_target = current_dist + self.range_miles
            
            for j in range(target_idx + 1, len(candidate_stops)):
                s = candidate_stops[j]
                if s['dist_from_start'] > max_reach_from_target:
                    break
                if s['price'] < curr_price:
                     has_cheaper_ahead = True
                     next_cheaper_dist = s['dist_from_start']
                     break
            
            # Logic:
            fuel_needed = 0
            if has_cheaper_ahead:
                dist_to_cheaper = next_cheaper_dist - current_dist
                fuel_required = dist_to_cheaper / self.mpg
                if current_fuel >= fuel_required:
                    fuel_to_buy = 0 # Don't buy, we have enough
                else:
                    fuel_to_buy = fuel_required - current_fuel
            else:
                # No cheaper station ahead. Fill up.
                # Do we need to fill FULL? Yes, it's the cheapest in this sector.
                # Unless destination is reachable?
                if current_dist + self.range_miles >= total_route_len:
                     # Reachable! Buy just enough to open champagne at destination
                     dist_remaining = total_route_len - current_dist
                     fuel_required = dist_remaining / self.mpg
                     if current_fuel >= fuel_required:
                         fuel_to_buy = 0
                     else:
                         fuel_to_buy = fuel_required - current_fuel
                else:
                    fuel_to_buy = self.tank_capacity - current_fuel
            
            if fuel_to_buy > 0:
                cost = fuel_to_buy * curr_price
                total_cost += cost
                current_fuel += fuel_to_buy
                stops_plan.append({
                    'opis_id': target_candidate['station'].opis_id,
                    'name': target_candidate['station'].truckstop_name,
                    'city': target_candidate['station'].city,
                    'state': target_candidate['station'].state,
                    'price': curr_price,
                    'gallons': round(fuel_to_buy, 2),
                    'cost': round(cost, 2),
                    'lat': target_candidate['lat'],
                    'lon': target_candidate['lon']
                })

        return {'stops': stops_plan, 'total_cost': round(total_cost, 2)}
        
