import csv
import glob
import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

def analyze_csv(filepath):
    records = []
    with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
        reader = csv.reader(f)
        for row in reader:
            if len(row) < 2:
                continue
            pc_time = row[0].strip()
            telemetry_str = ",".join(row[1:]).strip()
            telemetry = [x.strip() for x in telemetry_str.split(',')]

            if len(telemetry) != 4:
                continue

            try:
                rx_millis = int(telemetry[0])
                seq_num = int(telemetry[1])
                tx_millis = int(telemetry[2])
                payload_size = int(telemetry[3])
                records.append({
                    'pc_time': pc_time,
                    'rx_millis': rx_millis,
                    'seq_num': seq_num,
                    'tx_millis': tx_millis,
                    'payload_size': payload_size
                })
            except ValueError:
                continue

    df = pd.DataFrame(records)
    if df.empty:
        return None

    # Tekrar eden paket varsa benzersiz seq_num üzerinden sırala
    df = df.drop_duplicates(subset=['seq_num']).sort_values('seq_num').reset_index(drop=True)

    # Seri port satır bozulmalarını (diff > 250 olan yapay sıçramaları) filtrele
    diffs = df['seq_num'].diff()
    df = df[(diffs.isna()) | ((diffs >= 1) & (diffs <= 250))].reset_index(drop=True)
    if len(df) < 2:
        return None

    first_seq = df['seq_num'].iloc[0]
    last_seq = df['seq_num'].iloc[-1]
    expected_packets = (last_seq - first_seq) + 1
    received_packets = len(df)

    # 1. Ham PDR (%)
    pdr = (received_packets / expected_packets) * 100.0

    # 2. Goodput (kbps)
    duration_sec = (df['tx_millis'].iloc[-1] - df['tx_millis'].iloc[0]) / 1000.0
    total_bits = df['payload_size'].sum() * 8
    goodput_kbps = (total_bits / duration_sec) / 1000.0 if duration_sec > 0 else 0.0

    # 3. Paketler arası varış farkı (Inter-arrival Jitter)
    rx_diffs = df['rx_millis'].diff().dropna()
    tx_diffs = df['tx_millis'].diff().dropna()
    valid_jitter = (rx_diffs[tx_diffs <= 25] - tx_diffs[tx_diffs <= 25]).abs()
    mean_jitter_ms = valid_jitter.mean() if not valid_jitter.empty else 0.0

    # 4. Ardışık Kayıp Uzunluğu (Burst Loss Analysis - Outlier Filtreli)
    seq_gaps = df['seq_num'].diff().dropna() - 1
    lost_bursts = seq_gaps[(seq_gaps > 0) & (seq_gaps < 250)]
    max_burst_loss = int(lost_bursts.max()) if not lost_bursts.empty else 0
    avg_burst_loss = float(lost_bursts.mean()) if not lost_bursts.empty else 0.0

    return {
        'Dosya': os.path.basename(filepath),
        'Beklenen Paket': expected_packets,
        'Alınan Paket': received_packets,
        'Ham PDR (%)': round(pdr, 2),
        'Goodput (kbps)': round(goodput_kbps, 2),
        'Ort. Jitter (ms)': round(mean_jitter_ms, 3),
        'Maks. Ardışık Kayıp': max_burst_loss,
        'Ort. Kayıp Patlaması': round(avg_burst_loss, 2),
        'df': df
    }

def main():
    csv_files = sorted(glob.glob("**/*.csv", recursive=True))
    if not csv_files:
        print("Klasörde CSV dosyası bulunamadı!")
        return

    results = []
    for file in csv_files:
        res = analyze_csv(file)
        if res:
            results.append(res)

    if not results:
        print("CSV dosyaları okundu ancak geçerli 4 sütunlu telemetri verisi bulunamadı.")
        return

    summary_df = pd.DataFrame([{k: v for k, v in r.items() if k != 'df'} for r in results])
    print("\n=== DENEY SONUÇLARI ÖZET TABLOSU ===")
    print(summary_df.to_string(index=False))

    # Grafik Çizimi
    fig, axes = plt.subplots(2, 1, figsize=(12, 8.5))

    labels = [r['Dosya'].replace('.csv', '') for r in results]
    pdrs = [r['Ham PDR (%)'] for r in results]
    goodputs = [r['Goodput (kbps)'] for r in results]

    x = np.arange(len(labels))
    width = 0.38

    ax1 = axes[0]
    ax1.bar(x - width/2, pdrs, width, label='Ham PDR (%)', color='#2b5c8f')
    ax1.set_ylabel('Ham PDR (%)', color='#2b5c8f', fontweight='bold')
    ax1.set_ylim(0, 105)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, rotation=25, ha='right', fontsize=9)
    ax1.grid(axis='y', linestyle='--', alpha=0.5)

    ax1_twin = ax1.twinx()
    ax1_twin.bar(x + width/2, goodputs, width, label='Goodput (kbps)', color='#d95f02')
    ax1_twin.set_ylabel('Goodput (kbps)', color='#d95f02', fontweight='bold')
    ax1_twin.set_ylim(0, max(goodputs) * 1.25 if goodputs else 15)
    ax1.set_title('Wi-Fi Girişimi Altında Ham PDR ve Goodput Karşılaştırması', fontweight='bold')

    # Alt Grafik: Temizlenmiş ardışık paket kayıp patlamaları
    colors = ['#c0392b', '#27ae60', '#8e44ad', '#2980b9', '#d35400', '#16a085']
    for idx, res in enumerate(results):
        s_df = res['df'].copy()
        s_df['gap'] = (s_df['seq_num'].diff().fillna(1) - 1).clip(lower=0, upper=250)
        t_sec = (s_df['tx_millis'] - s_df['tx_millis'].iloc[0]) / 1000.0
        axes[1].plot(t_sec, s_df['gap'], color=colors[idx % len(colors)],
                     linewidth=1.1, alpha=0.8, label=res['Dosya'].replace('.csv', ''))
    axes[1].set_title("Zaman İçi Paket Kayıp Dağılımı Karşılaştırması", fontweight='bold')
    axes[1].set_xlabel('Zaman (Saniye)')
    axes[1].set_ylabel('Ardışık Kayıp Paket Sayısı')
    axes[1].legend(loc='upper right', ncol=3, fontsize=8)
    axes[1].grid(True, linestyle='--', alpha=0.5)

    plt.tight_layout()
    plt.savefig('analysis_results.png', dpi=300)
    print("\nTemiz grafik 'analysis_results.png' olarak kaydedildi.")
    plt.show()

if __name__ == "__main__":
    main()