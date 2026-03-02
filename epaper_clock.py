#!/usr/bin/env python3
import time
import logging
import subprocess
import ntplib
from PIL import Image, ImageDraw, ImageFont
from waveshare_epd import epd2in13_V3

logging.basicConfig(level=logging.INFO)

WEEKDAYS = ["月", "火", "水", "木", "金", "土", "日"]

FONT_NOTO_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_MONO_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

font_date = ImageFont.truetype(FONT_NOTO_BOLD, 24, index=0)
font_time = ImageFont.truetype(FONT_MONO_BOLD, 82)

NTP_SERVER = "ntp.nict.jp"
NTP_INTERVAL_SEC = 2 * 3600
NTP_STEP = 2 * 3600
NTP_MIN_INTERVAL = 2 * 3600


class NtpSync:
    def __init__(self):
        self.interval = NTP_INTERVAL_SEC
        self.last_sync = 0

    def maybe_sync(self):
        now = time.monotonic()
        if now - self.last_sync < self.interval:
            return
        self.last_sync = now
        try:
            c = ntplib.NTPClient()
            resp = c.request(NTP_SERVER, version=3)
            offset = abs(resp.offset)
            logging.info(f"NTP offset: {resp.offset:.4f}s from {NTP_SERVER}")
            if offset > 1.0:
                subprocess.run(
                    ["sudo", "date", "-s",
                     time.strftime("%Y-%m-%d %H:%M:%S",
                                   time.gmtime(resp.tx_time))],
                    capture_output=True,
                )
                logging.info("NTP: time corrected")
                self.interval = max(NTP_MIN_INTERVAL,
                                    self.interval - NTP_STEP)
            else:
                self.interval += NTP_STEP
            logging.info(f"NTP: next sync in {self.interval // 3600}h")
        except Exception as e:
            logging.warning(f"NTP sync failed: {e}")


def draw_clock():
    now = time.localtime()
    image = Image.new("1", (250, 122), 255)
    draw = ImageDraw.Draw(image)

    date_str = time.strftime("%Y", now) + "年" \
             + time.strftime("%m", now) + "月" \
             + time.strftime("%d", now) + "日" \
             + "(" + WEEKDAYS[now.tm_wday] + ")"
    draw.text((4, 0), date_str, font=font_date, fill=0)

    draw.line([(4, 34), (246, 34)], fill=0, width=1)

    time_str = time.strftime("%H:%M", now)
    bbox = draw.textbbox((0, 0), time_str, font=font_time)
    tw = bbox[2] - bbox[0]
    tx = (250 - tw) // 2
    draw.text((tx, 36), time_str, font=font_time, fill=0)

    # Rotate 180 degrees for upside-down mounting
    image = image.rotate(180)
    return image


def main():
    epd = epd2in13_V3.EPD()
    ntp = NtpSync()

    try:
        epd.init()
        epd.Clear(0xFF)

        base = draw_clock()
        epd.displayPartBaseImage(epd.getbuffer(base))

        while True:
            ntp.maybe_sync()
            image = draw_clock()
            epd.displayPartial(epd.getbuffer(image))
            time.sleep(30)

    except KeyboardInterrupt:
        logging.info("Interrupted")
    finally:
        epd.init()
        epd.Clear(0xFF)
        epd.sleep()
        logging.info("Sleep")


if __name__ == "__main__":
    main()
