"""
Google Maps Plugin for Semantic Kernel

This plugin provides functions for searching local businesses using the Google Maps Places API.
It uses the @kernel_function decorator to expose functions to Semantic Kernel.
"""

import structlog
from typing import Annotated, Optional
import httpx

from semantic_kernel.functions import kernel_function

from config import get_settings

logger = structlog.get_logger(__name__)


class GoogleMapsPlugin:
    """
    Plugin for searching local businesses using Google Maps Places API.
    
    This plugin is registered with Semantic Kernel and its functions can be
    automatically invoked by the AI agent when users ask about finding businesses.
    """
    
    def __init__(self):
        """Initialize the Google Maps plugin"""
        self.settings = get_settings()
        self.api_key = self.settings.google_maps_api_key
        self.places_url = "https://maps.googleapis.com/maps/api/place/textsearch/json"
        logger.info("GoogleMapsPlugin initialized")
    
    @kernel_function(
        name="find_local_business",
        description="Search for local businesses like restaurants, shops, or services in a specific location"
    )
    async def find_local_business(
        self,
        query: Annotated[str, "The type of business to search for (e.g., 'Indian restaurant', 'coffee shop', 'pharmacy')"],
        location: Annotated[str, "The location to search in (e.g., 'Wokingham', 'London', 'New York')"]
    ) -> Annotated[str, "Information about found businesses including names, addresses, and ratings"]:
        """
        Find local businesses using Google Maps Places API.
        
        This function is decorated with @kernel_function so it can be automatically
        invoked by Semantic Kernel when the AI determines it's needed.
        
        Args:
            query: Type of business to search for
            location: Location to search in
            
        Returns:
            Formatted string with business information
        """
        logger.info(
            "Searching for local businesses",
            query=query,
            location=location
        )
        
        try:
            # Construct the search query
            search_query = f"{query} in {location}"
            
            # Make request to Google Places API
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    self.places_url,
                    params={
                        "query": search_query,
                        "key": self.api_key
                    },
                    timeout=10.0
                )
                response.raise_for_status()
                data = response.json()
            
            # Check for API errors
            if data.get("status") != "OK":
                error_message = data.get("error_message", "Unknown error")
                logger.error(
                    "Google Places API error",
                    status=data.get("status"),
                    error=error_message
                )
                return f"I couldn't search for businesses at the moment. Error: {error_message}"
            
            # Parse results
            results = data.get("results", [])
            
            if not results:
                logger.info("No businesses found", query=search_query)
                return f"I couldn't find any {query} in {location}. Would you like to try a different search?"
            
            # Format top results (limit to top 3 for voice response)
            formatted_results = self._format_results(results[:3], query, location)
            
            logger.info(
                "Found businesses",
                count=len(results),
                returned=min(3, len(results))
            )
            
            return formatted_results
        
        except httpx.TimeoutException:
            logger.error("Request timeout")
            return "The search is taking too long. Please try again."
        
        except httpx.HTTPStatusError as e:
            logger.error("HTTP error", status_code=e.response.status_code)
            return "I encountered an error while searching. Please try again later."
        
        except Exception as e:
            logger.error("Unexpected error in find_local_business", error=str(e), exc_info=True)
            return "I'm sorry, I encountered an unexpected error. Please try again."
    
    def _format_results(self, results: list, query: str, location: str) -> str:
        """
        Format Google Places results into a natural voice-friendly response.
        
        Args:
            results: List of place results from Google Places API
            query: Original query
            location: Original location
            
        Returns:
            Formatted string suitable for voice response
        """
        if not results:
            return f"I couldn't find any {query} in {location}."
        
        # Start with a friendly introduction
        count = len(results)
        intro = f"I found {count} {'option' if count == 1 else 'options'} for {query} in {location}. "
        
        # Format each business
        business_info = []
        for i, place in enumerate(results, 1):
            name = place.get("name", "Unknown")
            address = place.get("formatted_address", "Address not available")
            rating = place.get("rating")
            user_ratings_total = place.get("user_ratings_total", 0)
            
            # Build business description
            business = f"{name}"
            
            # Add rating if available
            if rating:
                business += f", rated {rating} stars"
                if user_ratings_total:
                    business += f" from {user_ratings_total} reviews"
            
            # Add address (simplified for voice)
            # Extract main street address (before the city)
            address_parts = address.split(",")
            if address_parts:
                business += f", located at {address_parts[0].strip()}"
            
            business_info.append(business)
        
        # Combine all information
        if count == 1:
            return intro + business_info[0] + "."
        elif count == 2:
            return intro + business_info[0] + ", and " + business_info[1] + "."
        else:
            # For 3 businesses
            result = intro
            result += "First, " + business_info[0] + ". "
            result += "Second, " + business_info[1] + ". "
            result += "And third, " + business_info[2] + "."
            return result
    
    @kernel_function(
        name="get_place_details",
        description="Get detailed information about a specific place including phone number, opening hours, and website"
    )
    async def get_place_details(
        self,
        place_name: Annotated[str, "The name of the place to get details for"],
        location: Annotated[str, "The location where the place is located"]
    ) -> Annotated[str, "Detailed information about the place"]:
        """
        Get detailed information about a specific place.
        
        Args:
            place_name: Name of the place
            location: Location of the place
            
        Returns:
            Detailed place information
        """
        logger.info(
            "Getting place details",
            place_name=place_name,
            location=location
        )
        
        try:
            # First, search for the place to get its place_id
            search_query = f"{place_name} {location}"
            
            async with httpx.AsyncClient() as client:
                # Search for the place
                search_response = await client.get(
                    self.places_url,
                    params={
                        "query": search_query,
                        "key": self.api_key
                    },
                    timeout=10.0
                )
                search_response.raise_for_status()
                search_data = search_response.json()
            
            if search_data.get("status") != "OK" or not search_data.get("results"):
                return f"I couldn't find {place_name} in {location}."
            
            # Get the first result's place_id
            place_id = search_data["results"][0].get("place_id")
            
            if not place_id:
                return f"I found {place_name} but couldn't get detailed information."
            
            # Get place details
            details_url = "https://maps.googleapis.com/maps/api/place/details/json"
            
            async with httpx.AsyncClient() as client:
                details_response = await client.get(
                    details_url,
                    params={
                        "place_id": place_id,
                        "fields": "name,formatted_phone_number,opening_hours,website,rating,user_ratings_total",
                        "key": self.api_key
                    },
                    timeout=10.0
                )
                details_response.raise_for_status()
                details_data = details_response.json()
            
            if details_data.get("status") != "OK":
                return f"I couldn't get detailed information for {place_name}."
            
            result = details_data.get("result", {})
            return self._format_place_details(result)
        
        except Exception as e:
            logger.error("Error getting place details", error=str(e), exc_info=True)
            return "I couldn't get the details at this time. Please try again."
    
    def _format_place_details(self, place: dict) -> str:
        """Format place details for voice response"""
        name = place.get("name", "This place")
        details = [f"Here are the details for {name}."]
        
        phone = place.get("formatted_phone_number")
        if phone:
            details.append(f"Phone number: {phone}.")
        
        rating = place.get("rating")
        reviews = place.get("user_ratings_total")
        if rating:
            rating_text = f"It has a {rating} star rating"
            if reviews:
                rating_text += f" from {reviews} reviews"
            details.append(rating_text + ".")
        
        opening_hours = place.get("opening_hours", {})
        if opening_hours.get("open_now") is not None:
            status = "currently open" if opening_hours["open_now"] else "currently closed"
            details.append(f"It is {status}.")
        
        website = place.get("website")
        if website:
            details.append(f"You can visit their website at {website}.")
        
        return " ".join(details)
