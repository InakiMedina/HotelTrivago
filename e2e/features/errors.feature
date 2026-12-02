Feature: Error messages

  # The failures are simulated in the browser, the rest of the app is real.

  @TC-020
  Scenario: The network is down
    Given the network is down
    When I open the client portal
    Then I see the error "Check your internet connection"
    And I see a "Retry" button

  @TC-021
  Scenario: The server fails
    Given the server fails
    When I open the client portal
    Then I see the error "Something went wrong on our side. Please try again."
