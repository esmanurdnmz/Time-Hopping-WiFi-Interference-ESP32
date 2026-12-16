import csv
import glob
import os
import sys
import time
from datetime import datetime
import serial

BAUD_RATE = 115200
OUTPUT_DIR = "deney_verileri"


def find_esp32_port():
    """macOS üzerinde bağlı olan ESP32 USB-Serial portunu otomatik bulur."""
    patterns = ["/dev/cu.usbserial*", "/dev/cu.SLAB_USBtoUART*", "/dev/cu.usbmodem*"]
    ports = []
    for pattern in patterns:
        ports.extend(glob.glob(pattern))
    return ports[0] if ports else None


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    port = find_esp32_port()

    if not port:
        print("HATA: ESP32 seri portu bulunamadı. USB kablosunu kontrol edin.")
        print("Mevcut portlar:", glob.glob("/dev/cu.*"))
        sys.exit(1)

    senaryo = input("Deney senaryosu adını girin (örn: baseline_yuksuz, iperf3_kanal6, time_hopping): ").strip()
    if not senaryo:
        senaryo = "deney"

    zaman_damgasi = datetime.now().strftime("%Y%m%d_%H%M%S")
    dosya_yolu = os.path.join(OUTPUT_DIR, f"{senaryo}_{zaman_damgasi}.csv")

    print(f"\nBağlanılan Port: {port} @ {BAUD_RATE} baud")
    print(f"Kayıt Dosyası  : {dosya_yolu}")
    print("Kayıt başladı. Durdurmak için Ctrl+C tuşlarına basın...\n")

    try:
        with serial.Serial(port, BAUD_RATE, timeout=1) as ser, open(
            dosya_yolu, mode="w", newline="", encoding="utf-8"
        ) as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow(["pc_timestamp", "raw_telemetry"])

            time.sleep(1.5)
            ser.reset_input_buffer()

            paket_sayaci = 0
            while True:
                line = ser.readline().decode("utf-8", errors="replace").strip()
                if line:
                    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
                    writer.writerow([now_str, line])
                    csv_file.flush()
                    paket_sayaci += 1
                    print(f"[{paket_sayaci}] {now_str} -> {line}")

    except KeyboardInterrupt:
        print(f"\nKayıt kullanıcı tarafından durduruldu. Toplam satır: {paket_sayaci}")
        print(f"Veriler kaydedildi: {dosya_yolu}")
    except serial.SerialException as e:
        print(f"\nSeri port hatası: {e}")


if __name__ == "__main__":
    main()
