#pragma once
#include <stdint.h>

// The broker is deliberately shut down during a power outage. Retry by
// elapsed time, independent of BLE traffic, publish failures and boot age.
class MqttRetry {
 public:
  bool due(uint32_t now) const {
    return uint32_t(now - since) >= delayMs;
  }

  void failed(uint32_t now) {
    since = now;
    delayMs = delayMs == 0 ? 5000 : delayMs >= 30000 ? 60000 : delayMs * 2;
  }

  void connected() { delayMs = 0; }

 private:
  uint32_t since = 0;
  uint32_t delayMs = 0;
};
