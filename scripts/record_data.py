import serial
import serial.tools.list_ports
import time
import csv
from datetime import datetime

def find_esp32_port():
    ports = serial.tools.list_ports.comports()
    for p in ports:
        dev = p.device.lower()
        if "bluetooth" in dev or "debug" in dev:
            continue
        if "cu.usb" in dev or "cu.slab" in dev or "cu.wch" in dev:
            return p.device
    return None

def record_experiment(filename, duration_sec=60):
    port = find_esp32_port()
    if not port:
        print("HATA: USB portu bulunamadi! Alıcı ESP32 kablosunu kontrol et.")
        return

    print(f"Port aciliyor: {port}")
    ser = serial.Serial(port, 115200, timeout=0.2)
    ser.dtr = False
    ser.rts = False
    time.sleep(1.0)
    ser.reset_input_buffer()

    start_time = time.time()
    packet_count = 0
    print(f"'{filename}' dosyasina {duration_sec} saniyelik kayit basladi...")

    with open(filename, mode='w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["PC_Timestamp", "Telemetry"])

        while (time.time() - start_time) < duration_sec:
            raw = ser.readline()
            if not raw:
                continue
            line = raw.decode('utf-8', errors='ignore').strip()
            parts = line.split(",")
            if len(parts) == 4 and parts[1].isdigit():
                pc_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
                writer.writerow([pc_now, line])
                packet_count += 1
                if packet_count % 250 == 0:
                    print(f"  -> Kaydedilen paket: {packet_count}")

    ser.close()
    print(f"TAMAMLANDI! '{filename}' kaydedildi. Toplam paket: {packet_count}\n")

if __name__ == "__main__":
    dosya_adi = input("Kaydedilecek dosya adini gir (orn: 0M_baseline.csv): ").strip()
    if not dosya_adi.endswith(".csv"):
        dosya_adi += ".csv"
    record_experiment(dosya_adi, duration_sec=60)
