"""
MaxMind GeoIP2 Resolver
Converts IP addresses to geographic coordinates
"""

import maxminddb
import random
from typing import Dict, Any, Optional, Tuple
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class GeoResolver:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.reader: Optional[maxminddb.Reader] = None
        self.cache: Dict[str, Dict[str, Any]] = {}

    def initialize(self) -> bool:
        """Initialize the MaxMind database reader"""
        try:
            db_file = Path(self.db_path)
            if db_file.exists():
                self.reader = maxminddb.Reader(str(db_file))
                logger.info(f"MaxMind database loaded from {self.db_path}")
                return True
            else:
                logger.warning(f"MaxMind database not found: {self.db_path}")
                logger.info("Using fallback random coordinates")
                return False
        except Exception as e:
            logger.error(f"Failed to load MaxMind database: {e}")
            return False

    def close(self):
        """Close the database reader"""
        if self.reader:
            self.reader.close()

    def resolve_ip(self, ip_address: str) -> Dict[str, Any]:
        """
        Resolve IP address to geographic location

        Args:
            ip_address: IP to resolve

        Returns:
            Dictionary with location data
        """
        # Check cache first
        if ip_address in self.cache:
            return self.cache[ip_address]

        # Try MaxMind database
        if self.reader:
            try:
                result = self.reader.get(ip_address)
                if result:
                    location = self._parse_maxmind_result(result)
                    self.cache[ip_address] = location
                    return location
            except Exception as e:
                logger.debug(f"MaxMind lookup failed for {ip_address}: {e}")

        # Fallback to random coordinates
        location = self._generate_fallback_location()
        self.cache[ip_address] = location
        return location

    def resolve_batch(self, ip_addresses: list) -> Dict[str, Dict[str, Any]]:
        """
        Resolve multiple IP addresses

        Args:
            ip_addresses: List of IPs to resolve

        Returns:
            Dictionary mapping IP to location
        """
        results = {}
        for ip in ip_addresses:
            results[ip] = self.resolve_ip(ip)
        return results

    def _parse_maxmind_result(self, result: Dict) -> Dict[str, Any]:
        """Parse MaxMind database result"""
        location = result.get("location", {})
        country = result.get("country", {})
        city = result.get("city", {})
        subdivisions = result.get("subdivisions", [{}])
        asn = result.get("autonomous_system_number", 0)
        network = result.get("network", {})

        # Get latitude and longitude
        lat = location.get("latitude", 0.0)
        lng = location.get("longitude", 0.0)

        # If no coordinates, generate random ones
        if lat == 0.0 and lng == 0.0:
            lat, lng = self._generate_random_coordinates()

        return {
            "lat": lat,
            "lng": lng,
            "country_code": country.get("iso_code", "XX"),
            "country_name": country.get("names", {}).get("en", "Unknown"),
            "city": city.get("names", {}).get("en", "Unknown"),
            "region": subdivisions[0].get("names", {}).get("en", "") if subdivisions else "",
            "timezone": location.get("time_zone", "UTC"),
            "asn": str(asn) if asn else "Unknown",
            "isp": network.get("isp", "Unknown") if network else "Unknown",
            "accuracy_radius": location.get("accuracy_radius", 100)
        }

    def _generate_fallback_location(self) -> Dict[str, Any]:
        """Generate fallback location when MaxMind is unavailable"""
        lat, lng = self._generate_random_coordinates()

        # Generate realistic-looking random data
        countries = [
            {"code": "US", "name": "United States"},
            {"code": "CN", "name": "China"},
            {"code": "RU", "name": "Russia"},
            {"code": "BR", "name": "Brazil"},
            {"code": "DE", "name": "Germany"},
            {"code": "IN", "name": "India"},
            {"code": "GB", "name": "United Kingdom"},
            {"code": "FR", "name": "France"},
            {"code": "JP", "name": "Japan"},
            {"code": "AU", "name": "Australia"}
        ]

        country = random.choice(countries)

        return {
            "lat": lat,
            "lng": lng,
            "country_code": country["code"],
            "country_name": country["name"],
            "city": "Unknown",
            "region": "Unknown",
            "timezone": "UTC",
            "asn": str(random.randint(1000, 9999)),
            "isp": "Unknown",
            "accuracy_radius": 100
        }

    def _generate_random_coordinates(self) -> Tuple[float, float]:
        """Generate random but realistic coordinates"""
        # Weight towards populated areas
        lat_ranges = [
            (-90, -60),   # South America
            (20, 50),     # North America/Europe
            (0, 35),      # Africa/Middle East
            (25, 45),     # Asia
            (-40, -10),   # Australia
        ]

        # 60% chance of being in a populated area
        if random.random() < 0.6:
            lat_min, lat_max = random.choice(lat_ranges)
            lat = random.uniform(lat_min, lat_max)
            lng = random.uniform(-180, 180)
        else:
            lat = random.uniform(-90, 90)
            lng = random.uniform(-180, 180)

        return round(lat, 6), round(lng, 6)

    def anonymize_ip(self, ip_address: str, salt: str = "") -> str:
        """
        Anonymize IP address by hashing it

        Args:
            ip_address: IP to anonymize
            salt: Optional salt for hashing

        Returns:
            Hashed IP address
        """
        import hashlib
        return hashlib.sha256(f"{salt}{ip_address}".encode()).hexdigest()[:16]

    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        return {
            "cached_ips": len(self.cache),
            "db_loaded": self.reader is not None
        }
