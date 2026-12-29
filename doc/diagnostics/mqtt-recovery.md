# Broker outage recovery

The broker may shut down before the power station. A failed reconnect used
to zero the last-message timestamp, so the next watchdog check could compare
the timeout against the entire uptime. A 300-second timeout then triggered
restarts every five minutes plus boot time. Failed writes also advanced the
same timestamp. Neither measurement was a reliable indication of broker health.

## Behaviour in 0.1.1-recovery.1

- One FreeRTOS worker owns PubSubClient, including all network waits. BLE
  polling and the web server run independently. Failed connections back off
  for 5, 10, 20, 40 and then 60 seconds, using elapsed unsigned milliseconds.
- Samples produced while offline are dropped. Reconnection empties the queue
  before subscribing again. Samples older than five seconds are discarded.
  A stale battery value should never masquerade as a new reading.
- The MQTT timestamp is the last successful local publish call. Delivery to
  a subscriber needs independent verification. The bridge sends device status
  on a Bluetooth transition as well as on the periodic timer.
- Only one BLE read may be outstanding. A missing reply causes a disconnect
  after 15 seconds so a late frame cannot be attributed to a different page.
  The separate BLE watchdog remains in place.
- The web UI and device topic expose the ESP-IDF reset reason and an RTC RAM
  boot count. Loss of RTC memory starts a new series. These are diagnostic
  clues, not a persistent record of USB voltage or outage duration.

## Checks

Run both Python scripts in the tests directory with a C++17 compiler.
The parser test uses AddressSanitizer and UndefinedBehaviorSanitizer. The
broker test uses virtual time, real service-loop code and mocked transports.
Neither exercises the ESP32 radio or task scheduling.

For a hardware outage test, use a bench broker. With Bluetooth data flowing,
stop that broker for over an hour. Check that uptime keeps increasing, the BLE
reply timestamp advances and no further successful publishes are reported.
Restore the broker and verify a new battery reading and command subscriptions.
Avoid interrupting a production broker to perform this test.
