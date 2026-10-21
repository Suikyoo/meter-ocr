#include <cstdlib>
#include <cstring>
#include <mutex>

#include "app.h"
#include "camera.h"
#include "esp_log.h"
#include "esp_system.h"
#include "freertos/FreeRTOS.h"
#include "img_converters.h"
#include "freertos/task.h"
#include "net.h"
#include "nvs_flash.h"
#include "web.h"

static const char *TAG = "main";

static std::mutex s_mutex;
static MeterConfig s_config;
static Reading s_last;

MeterConfig app_config() {
  std::lock_guard<std::mutex> lock(s_mutex);
  return s_config;
}

void app_set_config(const MeterConfig &cfg) {
  std::lock_guard<std::mutex> lock(s_mutex);
  s_config = cfg;
}

Reading app_last_reading() {
  std::lock_guard<std::mutex> lock(s_mutex);
  return s_last;
}

static void reading_task(void *) {
  while (true) {
    MeterConfig cfg = app_config();
    if (cfg.digits.empty()) {
      ESP_LOGI(TAG, "no digit boxes configured yet, open the setup page");
      vTaskDelay(pdMS_TO_TICKS(10000));
      continue;
    }
    Reading r = reader_read(cfg);
    ESP_LOGI(TAG, "%s raw=%s value=%.3f min_conf=%.2f offset=(%d,%d)", r.status.c_str(),
             r.raw.c_str(), r.value, r.min_conf, r.dx, r.dy);
    mqtt_publish_reading(reading_to_json(r, false));
    {
      std::lock_guard<std::mutex> lock(s_mutex);
      s_last = std::move(r);
    }
    vTaskDelay(pdMS_TO_TICKS(cfg.interval_s * 1000));
  }
}

// Sends the camera view so the server can detect the digit zones. Once after MQTT connects, then
// every CONFIG_METER_IMAGE_INTERVAL_MIN minutes (0 = once only).
static void image_task(void *) {
  if (strlen(CONFIG_METER_MQTT_URI) == 0) vTaskDelete(nullptr);
  bool sent_once = false;
  while (true) {
    if (!mqtt_is_connected()) {  // nothing to send to yet; do not fire the flash for nothing
      vTaskDelay(pdMS_TO_TICKS(5000));
      continue;
    }
    camera_fb_t *fb = camera_capture(!app_config().led_display);
    uint8_t *jpg = nullptr;
    size_t len = 0;
    bool ok = fb && frame2jpg(fb, 70, &jpg, &len);
    if (fb) camera_release(fb);
    if (ok && mqtt_publish_image(jpg, len)) {
      ESP_LOGI(TAG, "published image, %u bytes", (unsigned)len);
      sent_once = true;
    }
    free(jpg);
    if (sent_once && CONFIG_METER_IMAGE_INTERVAL_MIN == 0) break;
    // Retry soon until the first image is out, then follow the interval.
    // Wait in one-minute steps: minutes * 60000 ms * tick rate overflows 32 bits above ~715 min.
    int minutes = sent_once ? CONFIG_METER_IMAGE_INTERVAL_MIN : 0;
    if (minutes == 0) {
      vTaskDelay(pdMS_TO_TICKS(15000));
    } else {
      for (int i = 0; i < minutes; i++) vTaskDelay(pdMS_TO_TICKS(60000));
    }
  }
  vTaskDelete(nullptr);
}

extern "C" void app_main() {
  esp_err_t err = nvs_flash_init();
  if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
    ESP_ERROR_CHECK(nvs_flash_erase());
    err = nvs_flash_init();
  }
  ESP_ERROR_CHECK(err);

  config_load(s_config);
  if (!camera_init() || !reader_init()) {
    ESP_LOGE(TAG, "startup failed, restarting in 10 s");
    vTaskDelay(pdMS_TO_TICKS(10000));
    esp_restart();
  }

  wifi_connect();
  mqtt_start();
  web_start();

  xTaskCreatePinnedToCore(reading_task, "reading", 8192, nullptr, 5, nullptr, 1);
  xTaskCreatePinnedToCore(image_task, "image", 6144, nullptr, 3, nullptr, 1);
}
