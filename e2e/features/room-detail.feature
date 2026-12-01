Feature: Room detail

  # Known defect: the API returns {"room": {...}} (contracts/openapi.yaml), but the
  # frontend reads the room at the top level, so the page shows no name or photos.
  @TC-017 @fail
  Scenario: Open an existing room
    When I open the detail page of room "R-002"
    Then I see 3 photos
    And I see the amenities "Wi-Fi, Balcony"
    And I see the price "1500" per night

  @TC-017
  Scenario: Open a room that does not exist
    When I open the detail page of room "R-999"
    Then I see the message "Room not found"
