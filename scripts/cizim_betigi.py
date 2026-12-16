import pandas as pd
import matplotlib.pyplot as plt
import glob
import os

# deney_verileri klasorundeki tum CSV dosyalarini otomatik okur
dosyalar = sorted(glob.glob("deney_verileri/*.csv"))

isimler = []
pdr_degerleri = []
goodput_degerleri = []

for dosya in dosyalar:
    df = pd.read_csv(dosya)
    if len(df) < 2:
        continue

    deney_adi = os.path.basename(dosya).replace(".csv", "")
    alinan = len(df)
    beklenen = (df["SEQ_NUM"].iloc[-1] - df["SEQ_NUM"].iloc[0]) + 1
    pdr = (alinan / beklenen) * 100

    toplam_byte = df["LEN"].sum()
    sure_sn = (df["RX_TIME"].iloc[-1] - df["RX_TIME"].iloc[0]) / 1000.0
    goodput = (toplam_byte * 8) / (sure_sn * 1000.0) if sure_sn > 0 else 0

    isimler.append(deney_adi)
    pdr_degerleri.append(pdr)
    goodput_degerleri.append(goodput)

# Grafikleri ciz
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

ax1.bar(isimler, pdr_degerleri, color='steelblue')
ax1.set_title("Girisim Yukune Gore Raw PDR (%)")
ax1.set_ylabel("PDR (%)")
ax1.set_ylim(0, 110)
ax1.tick_params(axis='x', rotation=25)

ax2.bar(isimler, goodput_degerleri, color='darkorange')
ax2.set_title("Girisim Yukune Gore Goodput (kbps)")
ax2.set_ylabel("Goodput (kbps)")
ax2.tick_params(axis='x', rotation=25)

plt.tight_layout()
plt.savefig("deney_verileri/karsilastirma_grafigi.png", dpi=300)
plt.show()