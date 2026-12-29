#include "BluettiConfig.h"
#include "MQTT.h"
#include "PayloadParser.h"
#include "BWifi.h"


uint16_t parse_uint_field(uint8_t data[]) {
  return ((uint16_t)data[0] << 8) | (uint16_t)data[1];
}

bool parse_bool_field(uint8_t data[]) {
  return (data[1]) == 1;
}

float parse_decimal_field(uint8_t data[], uint8_t scale) {
  uint16_t raw_value = ((uint16_t)data[0] << 8) | (uint16_t)data[1];
  return (raw_value) / pow(10, scale);
}

float parse_version_field(uint8_t data[]) {

  uint16_t low = ((uint16_t)data[0] << 8) | (uint16_t)data[1];
  uint16_t high = ((uint16_t)data[2] << 8) | (uint16_t)data[3];
  long val = (low) | (high << 16);

  return (float)val / 100;
}

uint64_t parse_serial_field(uint8_t data[]) {

  uint16_t val1 = ((uint16_t)data[0] << 8) | (uint16_t)data[1];
  uint16_t val2 = ((uint16_t)data[2] << 8) | (uint16_t)data[3];
  uint16_t val3 = ((uint16_t)data[4] << 8) | (uint16_t)data[5];
  uint16_t val4 = ((uint16_t)data[6] << 8) | (uint16_t)data[7];

  uint64_t sn = ((((uint64_t)val1) | ((uint64_t)val2 << 16)) | ((uint64_t)val3 << 32)) | ((uint64_t)val4 << 48);

  return sn;
}

String parse_string_field(uint8_t data[]) {
  return String((char*)data);
}

// not implemented yet, leads to nothing
String parse_enum_field(uint8_t data[]){
    return "";
}

void parse_bluetooth_data(uint8_t page, uint8_t offset, uint8_t* pData, size_t length){
  if (length < HEADER_SIZE) return;
  char Byte_In_Hex_offset[3];
  char Byte_In_Hex_page[3];
  snprintf(Byte_In_Hex_offset, sizeof(Byte_In_Hex_offset), "%x", offset);
  snprintf(Byte_In_Hex_page, sizeof(Byte_In_Hex_page), "%x", page);
  
    switch(pData[1]){
      // range request

    case 0x03:

      for (int i = 0; i < sizeof(bluetti_device_state) / sizeof(device_field_data_t); i++) {


            // filter fields not in range, reworked by https://github.com/AlexBurghardt
            // the original code didn't work completely and skipped some fields to be published
            if(
              // it's the correct page
              bluetti_device_state[i].f_page == page && 
              // data offset greater than or equal to page offset
              bluetti_device_state[i].f_offset >= offset &&
              // local offset does not exceed the page length, likely not needed because of the last condition check
              ((2* ((int)bluetti_device_state[i].f_offset - (int)offset)) + HEADER_SIZE) <= length &&
              // local offset + data size do not exceed the page length
              ((2* ((int)bluetti_device_state[i].f_offset - (int)offset + bluetti_device_state[i].f_size)) + HEADER_SIZE) <= length
            ){
    
                const size_t start = HEADER_SIZE - 1 +
                    2 * (bluetti_device_state[i].f_offset - offset);
                const size_t bytes = 2 * bluetti_device_state[i].f_size;
                // Exactly the register bytes, with room for a string terminator.
                uint8_t data_payload_field[2 * INT8_MAX + 1];
                if (bytes == 0 || bytes >= sizeof(data_payload_field)) continue;
                memcpy(data_payload_field, pData + start, bytes);
                data_payload_field[bytes] = 0;

                switch (bluetti_device_state[i].f_type){
                 
                  case UINT_FIELD:
                    publishTopic(bluetti_device_state[i].f_name, String(parse_uint_field(data_payload_field)));
                    break;
    
                  case BOOL_FIELD:
                    publishTopic(bluetti_device_state[i].f_name, String((int)parse_bool_field(data_payload_field)));
                    break;
    
                  case DECIMAL_FIELD:
                    publishTopic(bluetti_device_state[i].f_name, String(parse_decimal_field(data_payload_field, bluetti_device_state[i].f_scale ), 2) );
                    break;
    
                  case SN_FIELD:  
                    char sn[21];
                    snprintf(sn, sizeof(sn), "%llu", parse_serial_field(data_payload_field));
                    publishTopic(bluetti_device_state[i].f_name, String(sn));
                    break;
    
                  case VERSION_FIELD:
                    publishTopic(bluetti_device_state[i].f_name, String(parse_version_field(data_payload_field),2) );    
                    break;

                  case STRING_FIELD:
                    publishTopic(bluetti_device_state[i].f_name, parse_string_field(data_payload_field));
                    break;
                  // doesn't work yet, not implemented further
                  case ENUM_FIELD:
                    publishTopic(bluetti_device_state[i].f_name, parse_enum_field(data_payload_field));
                    break;
                  default:
                    break;
                  
                }
                
            }
            else{
              /* causes way too many messages, for debugging only
              //AddtoMsgView(String(millis()) + ": skip filtered field: "+ Byte_In_Hex_page + " offset: " + Byte_In_Hex_offset);
              */
            }
        }
        
        break; 
      case 0x06:
        AddtoMsgView(String(millis()) + ":skip 0x06 request! page: " + Byte_In_Hex_page + " offset: " + Byte_In_Hex_offset);
        break;
      default:
        AddtoMsgView(String(millis()) + ":skip unknow request! page: " + Byte_In_Hex_page + " offset: " + Byte_In_Hex_offset);
        break;

    }
    
}
