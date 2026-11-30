#include "anzeige.h"

Anzeige::Anzeige() {
    {
        auto cfg = bus_.config();
        cfg.spi_host = HSPI_HOST;
        cfg.spi_mode = 0;
        cfg.freq_write = 40000000;
        cfg.freq_read = 16000000;
        cfg.spi_3wire = false;
        cfg.use_lock = true;
        cfg.dma_channel = SPI_DMA_CH_AUTO;
        cfg.pin_sclk = 14;
        cfg.pin_mosi = 13;
        cfg.pin_miso = 12;
        cfg.pin_dc = 2;
        bus_.config(cfg);
        panel_.setBus(&bus_);
    }
    {
        auto cfg = panel_.config();
        cfg.pin_cs = 15;
        cfg.pin_rst = -1;  // haengt an EN, zusammen mit dem ESP32
        cfg.pin_busy = -1;
        cfg.panel_width = 240;
        cfg.panel_height = 320;
        cfg.offset_x = 0;
        cfg.offset_y = 0;
        cfg.offset_rotation = 0;
        cfg.dummy_read_pixel = 8;
        cfg.dummy_read_bits = 1;
        cfg.readable = true;
#ifdef PULT_PANEL_ST7789
        bool umkehren = true;  // ST7789 zeigt sonst ein Negativ
#else
        bool umkehren = false;
#endif
#ifdef PULT_FARBEN_UMKEHREN
        umkehren = !umkehren;
#endif
        cfg.invert = umkehren;
        cfg.rgb_order = false;
        cfg.dlen_16bit = false;
        cfg.bus_shared = false;
        panel_.config(cfg);
    }
    {
        auto cfg = licht_.config();
        cfg.pin_bl = 21;
        cfg.invert = false;
        cfg.freq = 44100;
        cfg.pwm_channel = 7;
        licht_.config(cfg);
        panel_.setLight(&licht_);
    }
    {
        auto cfg = touch_.config();
        // Grobe Rohwerte; die Kalibrierung beim ersten Start ersetzt sie.
        cfg.x_min = 300;
        cfg.x_max = 3900;
        cfg.y_min = 200;
        cfg.y_max = 3800;
        cfg.pin_int = 36;
        cfg.bus_shared = false;
        cfg.offset_rotation = 0;
        cfg.spi_host = VSPI_HOST;
        cfg.freq = 1000000;
        cfg.pin_sclk = 25;
        cfg.pin_mosi = 32;
        cfg.pin_miso = 39;
        cfg.pin_cs = 33;
        touch_.config(cfg);
        panel_.setTouch(&touch_);
    }
    setPanel(&panel_);
}
