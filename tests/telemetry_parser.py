"""Exercise real register parsing using synthetic data, with no hardware or secrets."""
from pathlib import Path
import os
import subprocess

root = Path(__file__).resolve().parents[1]
out = root / "build" / "host-test"
out.mkdir(parents=True, exist_ok=True)


def stripped(name):
    source = (root / "Bluetti_ESP32" / name).read_text()
    return "\n".join(line for line in source.splitlines() if not line.startswith("#include"))


program = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cmath>
#include <cstring>
#include <map>
#include <string>
struct String : std::string {
  using std::string::string;
  String(unsigned long value): std::string(std::to_string(value)) {}
  String(int value): std::string(std::to_string(value)) {}
  String(float value, int): std::string(std::to_string(value)) {}
};
unsigned long millis() { return 0; }
void AddtoMsgView(std::string) {}
''' + stripped("DeviceType.h") + "\n" + stripped("Device_AC300.h") + "\n" + stripped("PayloadParser.h") + r'''
std::map<field_names, std::string> fields;
void publishTopic(field_names name, String value) { fields[name] = value; }
''' + stripped("PayloadParser.cpp") + r'''
int main() {
  uint8_t frame[85] = {1, 3, 80};
  memset(frame + 3, 'X', 14);         // Fixed-width type without a terminator.
  memset(frame + 17, 255, 8);         // Largest 64-bit serial.
  frame[3 + 2*(0x2b-0x0a) + 1] = 83;
  parse_bluetooth_data(0, 0x0a, frame, sizeof(frame));
  assert(fields[DEVICE_TYPE] == std::string(14,'X'));
  assert(fields[SERIAL_NUMBER] == "18446744073709551615");
  assert(fields[TOTAL_BATTERY_PERCENT] == "83");
  fields.clear();
  parse_bluetooth_data(0, 0x0a, frame, 22);
  assert(!fields.count(SERIAL_NUMBER) && !fields.count(TOTAL_BATTERY_PERCENT));
  for (const auto &page : bluetti_polling_command) {
    uint8_t reply[260] = {1,3};
    reply[2] = page.f_size * 2;
    parse_bluetooth_data(page.f_page, page.f_offset, reply, reply[2]+5);
  }
  puts("PASS: core SOC, full-width fields, truncated frame and all polling pages");
}
'''
subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-fsanitize=address,undefined",
                "-x", "c++", "-", "-o", str(out / "parser")], input=program, text=True,
               env=dict(os.environ, TMPDIR=str(out)), check=True)
subprocess.run([str(out / "parser")], check=True, env=dict(os.environ, UBSAN_OPTIONS="halt_on_error=1"))
