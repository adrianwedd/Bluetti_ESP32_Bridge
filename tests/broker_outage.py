"""Run the firmware's MQTT service loop against a virtual clock and transport.

Run from the project root with python3 tests/broker_outage.py. No board, Wi-Fi
credentials or live broker are used. Only the I/O boundaries are simulated.
"""
from pathlib import Path
import os
import subprocess

root = Path(__file__).resolve().parents[1]
out = root / "build" / "host-test"
out.mkdir(parents=True, exist_ok=True)
source = (root / "Bluetti_ESP32/MQTT.cpp").read_text()


def section(start, end):
    return source[source.index(start):source.index(end, source.index(start))]


program = r'''
#include <cassert>
#include <atomic>
#include <cstdio>
#include <string>
#include <queue>
#include "MqttRetry.h"
enum field_names { SOC };
using std::string;
string String(uint32_t t) { return std::to_string(t); }
void AddtoMsgView(string) {}
string map_field_name(field_names) { return "soc"; }
uint32_t clockMs = 0;
uint32_t millis() { return clockMs; }
struct Transport {
  bool available = false, failWrite = false;
  int attempts = 0, publications = 0;
  bool loop() { return available; }
  bool publish(const char *, const char *) {
    if (failWrite || !available) return false;
    ++publications;
    return true;
  }
  void stop() {}
} client;
auto &mqttClient = client;
struct Network {
  int link = 1;
  int status() { return link; }
} WiFi;
constexpr int WL_CONNECTED = 1, pdTRUE = 1;
constexpr double DEVICE_STATE_STATUS_UPDATE = 2.5;
constexpr int DEVICE_STATE_UPDATE = 5;
struct Config { const char *bluetti_device_id = "mock"; };
Config get_esp32_bluetti_settings() { return {}; }
bool bt = true;
bool isBTconnected() { return bt; }
using QueueHandle_t = void *;
''' + section("struct Reading {", "String map_field_name") + r'''
std::queue<Reading> pending;
void xQueueReset(void*) { pending = {}; }
bool xQueueReceive(void*, Reading *r, int) {
  if (pending.empty()) return false;
  *r = pending.front();
  pending.pop();
  return true;
}
void publishDeviceState() {
  previousDeviceStatePublish = millis();
  publish("device", "mock");
}
void publishDeviceStateStatus() {
  previousDeviceStateStatusPublish = millis();
  lastReportedBT = bt;
  publish("status", "mock");
}
bool connectBroker() {
  ++client.attempts;
  if (!client.available) return false;
  online = true;
  publishDeviceState();
  if (online) publishDeviceStateStatus();
  return online;
}
''' + section("static void serviceBroker()", "static void mqttTask") + r'''
int main() {
  // Offline before boot. First retry at five seconds, even without BLE.
  serviceBroker();
  clockMs = 4999; serviceBroker(); assert(client.attempts == 1);
  clockMs = 5000; serviceBroker(); assert(client.attempts == 2);
  for (; clockMs < 7200000; clockMs += 20) serviceBroker();
  assert(client.attempts >= 120 && client.attempts <= 126);
  assert(!online && lastMQTTMessage == 0);
  pending.push({SOC,"old",clockMs});
  client.available = true;
  for (int i=0; i<=3000 && !online; ++i, clockMs+=20) serviceBroker();
  assert(online && client.publications == 2 && pending.empty());
  auto before = lastMQTTMessage.load();
  pending.push({SOC,"old",clockMs-5001});
  serviceBroker(); assert(lastMQTTMessage == before);
  pending.push({SOC,"new",clockMs});
  serviceBroker(); assert(lastMQTTMessage == clockMs);
  // A failed publish must not count as a successful delivery.
  before = clockMs++;
  client.failWrite = true;
  pending.push({SOC,"new",clockMs});
  serviceBroker(); assert(!online && lastMQTTMessage == before);
  client.failWrite = false;
  clockMs += 5000; serviceBroker(); assert(online);
  bt = false; serviceBroker(); assert(!lastReportedBT);
  bt = true; serviceBroker(); assert(lastReportedBT);
  // After long uptime the broker disappears and Wi-Fi also drops.
  clockMs = UINT32_MAX - 3000;
  client.available = false; serviceBroker(); assert(!online);
  int attempts = client.attempts;
  clockMs += 4999; serviceBroker(); assert(client.attempts == attempts);
  clockMs++; serviceBroker(); assert(client.attempts == attempts + 1);
  WiFi.link = 0; clockMs += 3600000; serviceBroker();
  assert(client.attempts == attempts + 1);
  WiFi.link = 1; client.available = true; serviceBroker(); assert(online);
  puts("PASS: two virtual hours offline, reconnect, stale data, failed write, BLE status, wraparound and Wi-Fi loss");
}
'''
subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-I", str(root / "Bluetti_ESP32"),
                "-x", "c++", "-", "-o", str(out / "broker")], input=program, text=True,
               env=dict(os.environ, TMPDIR=str(out)), check=True)
subprocess.run([str(out / "broker")], check=True)
