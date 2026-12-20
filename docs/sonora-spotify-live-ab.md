# Benchmark Spotify live di Intel N100

Baseline memakai `2516cc4`. Kandidat memakai runtime `c6b073d` dengan worker Rust yang ditunjuk secara eksplisit. Keduanya memakai binary Soloist resmi yang sama dari profil Sonora Flatpak. Pengujian menggunakan pairing yang sudah tersedia dan mengizinkan pembaruan sesi normal. Katalog berhasil memakai izin baca yang sudah tersedia.

Panel 47 × 28 memakai tmux privat. Satu sink virtual PipeWire privat menerima audio dari kedua versi. Setiap putaran memakai daemon baru, cache audio dalam direktori sementara dan URI lagu yang sama. Urutan putaran adalah baseline, Rust, Rust, baseline, baseline, Rust. Governor CPU adalah `powersave`. Empat fase dalam satu putaran, siap tanpa playback, playback dengan lirik, playback dengan spektrum dan dijeda, masing-masing diukur selama sepuluh detik. Sampel diambil sekitar sekali per detik. Posisi dan riwayat dengar pada akun dapat berubah selama uji.

## Hasil tiga putaran per varian

Angka memori dalam MiB dan dijumlahkan untuk seluruh grup aplikasi. Tiap sel memuat median dari median putaran dan puncak teramati. Untuk CPU, puncak adalah rerata fase tertinggi di antara putaran. tmux dan layanan PipeWire privat berada di luar grup aplikasi.

| Metrik | Baseline | Rust |
| --- | ---: | ---: |
| PSS saat siap tanpa playback | 78,19 / 78,38 | 79,30 / 79,52 |
| PSS playback dengan lirik | 94,62 / 94,78 | 95,26 / 95,62 |
| PSS playback dengan spektrum | 108,43 / 108,92 | 98,94 / 99,34 |
| USS playback dengan spektrum | 85,78 / 86,15 | 76,49 / 76,91 |
| RSS playback dengan spektrum | 174,29 / 174,63 | 162,00 / 162,34 |
| SwapPss playback dengan spektrum | 0 / 0 | 0 / 0 |
| PSS dijeda setelah spektrum dipakai | 109,14 / 109,16 | 98,51 / 99,03 |
| CPU saat siap, % satu inti | 3,09 / 3,29 | 3,09 / 3,09 |
| CPU playback dengan lirik, % | 14,86 / 15,86 | 16,07 / 16,27 |
| CPU playback dengan spektrum, % | 12,17 / 12,64 | 11,46 / 11,56 |
| CPU dijeda, % | 1,50 / 1,70 | 1,10 / 1,20 |
| Thread playback dengan spektrum | 32 / 35 | 31 / 35 |
| Proses playback dengan spektrum | 5 / 5 | 5 / 5 |
| Tombol spektrum ke frame nonnol, ms | 365,8 / 369,3 | 304,8 / 305,6 |

Pada spektrum aktif, PSS turun 9,48 MiB atau sekitar 8,7%, dan CPU turun 0,71 poin persentase satu inti. Median PSS Soloist beserta helper sekitar 51,2 MiB pada kedua varian. PSS daemon turun dari 42,28 ke 31,52 MiB. Kandidat memenuhi rentang CPU 8–12% pada fase spektrum dalam seri ini. Sasaran PSS aktif 70–85 MiB, PSS idle 45–60 MiB, dan kurang dari 30 thread masih terbuka. Pada fase lirik sebelum spektrum dimuat, kandidat memperlihatkan median CPU dan PSS lebih tinggi pada sampel pendek.

Pencarian mengembalikan 10 item dan daftar playlist mengembalikan 3 item pada semua putaran. Cache lirik menghasilkan 93 baris pada trek uji. Semua putaran menghasilkan spektrum nonnol dan memakai helper yang ditetapkan. Reconnect terverifikasi satu kali per varian dengan menghentikan proses Soloist milik fixture, menunggu backend pengganti, lalu mengaktifkan pemutaran kembali.

Format stream ternegosiasi F32LE stereo 44,1 kHz dan counter error PipeWire adalah nol pada cuplikan sebelum dan setelah spektrum. Ini mengukur PCM di PipeWire. Bitrate transport efektif, keluaran DAC, dan kualitas akustik memerlukan pengukuran terpisah.

Pemeriksaan cleanup seri pertama diambil segera setelah soket dan stream hilang. Sampel itu menunjukkan proses tersisa pada tiga baseline dan satu kandidat. Runner menyelesaikan cleanup fixture pada semua putaran. Verifikasi lanjutan memberi proses waktu keluar dan mengukur waktu sampai soket, stream, dan proses aplikasi seluruhnya hilang.

## Stabilitas, perbandingan PCM dan cleanup

Uji lanjutan menjalankan spektrum selama 120 detik per varian. Semua 12 pengamatan graph per varian menunjukkan satu stream Soloist yang sama dalam keadaan running. Counter xrun/error tetap nol pada cuplikan awal dan akhir. Isi playlist berhasil dibuka dan mengembalikan 103 entri pada masing-masing versi. Reconnect setelah SIGTERM pada backend fixture berhasil pada kedua versi.

| Ukuran | Baseline | Rust |
| --- | ---: | ---: |
| PSS grup selama 120 detik, median / puncak MiB | 108,27 / 108,39 | 98,90 / 99,03 |
| CPU grup selama 120 detik, % satu inti | 10,08 | 10,96 |
| Cleanup otomatis setelah `q`, ms | 1.421,7 | 1.413,4 |

Kedua putaran lanjutan melepas proses aplikasi, soket IPC, dan stream secara otomatis. Dengan jeda verifikasi ini, proses yang masih teramati pada pemeriksaan seketika di seri pertama tidak terbukti sebagai proses tertinggal.

Probe PCM mengambil empat detik dari stream yang sama di kedua varian sebelum fase spektrum. Sebanyak **176.400 frame** F32LE stereo 44,1 kHz menghasilkan korelasi **1,0** di masing-masing kanal, selisih RMS **0 dB**, selisih maksimum **0**, dan lag penyelarasan **0 frame**. Angka ini memverifikasi kesetaraan numerik pada jendela PCM yang diukur. Probe tidak menyimpan audio mentah. [Data mentah pengukuran dan ringkasan PCM](previews/sonora-spotify-live-data.zip)

Rerata CPU kandidat lebih rendah pada seri pendek, sedangkan putaran stabilitas tunggal menunjukkan 10,08% → 10,96%. Data ini belum menunjukkan penghematan CPU yang konsisten pada setiap jendela. PSS spektrum turun pada kedua seri. Reconnect yang diuji adalah pemulihan proses Soloist; gangguan WAN dan endurance Spotify multi-jam masih di luar cakupan.

## Reproduksi

`tests/sonora_spotify_ab.py` membutuhkan checkout baseline dan kandidat, binary native `sonora-wave`, profil Sonora Flatpak yang sudah dipasangkan, serta izin katalog untuk pengujian pencarian dan playlist. Runner menolak sesi Sonora atau Soloist lain yang masih berjalan. Runner membuat sink dan direktori cache sementara. Ia memakai profil pairing yang ada, sehingga pembaruan sesi dan perubahan riwayat playback dapat terjadi.

```sh
/usr/bin/python3 tests/sonora_spotify_ab.py \
  --baseline /jalur/baseline --candidate . \
  --native /jalur/sonora-wave --seconds 10
```

Untuk probe lanjutan, pakai `--order baseline rust --seconds 5 --soak-seconds 120 --pcm --playlist-contents`. Gunakan `--track` dan `--query` untuk menetapkan fixture alternatif yang sama pada kedua varian. Runner mencetak metrik dan jumlah hasil, tanpa isi playlist, teks lirik, atau data kredensial.

## Race pada tes Pinfetch

`test_shell_timeout_stops_child` memeriksa `/proc/PID/stat` setelah command dibatalkan. Jika task hilang sebelum `open()`, Linux memberi `ENOENT`. Jika task hilang di antara `open()` dan `read()`, kernel juga dapat memberi `ESRCH`. Probe dengan file descriptor yang dibuka sebelum proses direap menghasilkan `ESRCH` 25 dari 25 kali. Membuka path setelah proses direap menghasilkan `ENOENT` 25 dari 25 kali.

Perubahan hanya berada di `tests/test_pinfetch_runtime.py`. Tes memperlakukan kedua exception sebagai bukti task sudah hilang dan tetap gagal jika command masih hidup melewati tenggat. Ulangan target memberi baseline 29/30 dan versi yang diperbaiki 30/30. Suite penuh pada branch lulus 79 tes.
