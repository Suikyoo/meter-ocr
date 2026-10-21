#pragma once

#include <cstddef>
#include <cstdint>
#include <string>

// Connects to the WiFi network from menuconfig. Blocks until an IP is assigned.
void wifi_connect();

// Starts the MQTT client if a broker URI is configured. Uses "meter-<mac>" as the client ID,
// publishes a retained {"online":true,"ip":...} to <prefix>/<id>/status on every connect, and
// registers {"online":false} on the same topic as the last will.
void mqtt_start();

// Publishes a reading JSON to <prefix>/<id>/reading.
void mqtt_publish_reading(const std::string &payload);

// Publishes a JPEG to <prefix>/<id>/image (retained, QoS 1). Returns false when MQTT is off or
// not connected, or the client refused the message.
bool mqtt_publish_image(const uint8_t *jpeg, size_t len);

// True while the MQTT client is connected to the broker.
bool mqtt_is_connected();
