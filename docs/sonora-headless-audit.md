# Audit Sonora headless di Intel N100

Basis audit adalah `2516cc4`, sama dengan `origin/main` saat checkout. Seri baru memakai GStreamer lokal, D-Bus dan PipeWire privat, serta WAV stereo sintetik di null sink. Pada seri pendek yang diulang bergantian, dua panel dengan spektrum memakai median **8,63% → 6,97% → 5,98%** dari satu inti untuk baseline, jalur Python setelah optimasi, dan kandidat Rust. Untuk satu panel, PSS aktif turun **53,5 → 44,0 MiB** pada kandidat Rust. Baseline dan kandidat kemudian diukur dengan akun Spotify yang sama dalam [benchmark live terpisah](sonora-spotify-live-ab.md).

## Temuan dan keputusan

| Area | Mekanisme yang ditemukan | Keputusan |
| --- | --- | --- |
| TUI dan input | [Loop panel](../terminal/sonora/bin/spotify-panel) membangunkan terminal setiap 200 ms, ditambah tiap paket IPC. [View](../terminal/sonora/config/sonora_ui.py) menghapus layar ketika tick maskot, mode, atau data pembanding berubah. Curses menyaring sebagian output, tetapi Python masih membentuk ulang judul, tab dan footer. | Batch input dan paket; hitung tenggat progres dan lirik dari posisi playback. Perbarui region maskot, progres, lirik, atau bar yang berubah. Gunakan pipe untuk SIGWINCH agar resize tetap responsif ketika tidak ada timer tampilan. |
| Capture dan FFT | [Wave](../terminal/sonora/config/sonora_wave.py) memakai executor untuk menjalankan `pw-dump`, lalu satu proses `pw-record`. Impor NumPy lazimnya bertahan sampai daemon keluar. Daemon sudah memakai satu FFT stereo untuk seluruh lebar yang sedang diminta. | Worker [Rust](../terminal/sonora/native-wave/src/main.rs) memakai registry dan stream PipeWire, ring buffer PCM, serta scratch RustFFT. Daemon mempertahankan pemetaan band dan smoothing. Jalur Python lama tersedia sebagai fallback. |
| Antrean | [Event Soloist](../terminal/sonora/config/sonora_soloist.py) sebelumnya menyimpan hingga 100 objek JSON provider, termasuk dekorasi yang tidak dipakai picker. | Ubah setiap entri menjadi pilihan judul, artis dan URI saat event masuk. Fixture 100 entri dengan payload sekitar 1,5 MB menahan median heap Python 1.562.444 → 23.276 byte, tiga ulangan `tracemalloc` setelah koleksi. Puncak parsing sekitar 1,6 MB pada kedua versi. Angka fixture menguji batas objek, dengan ukuran metadata provider yang bervariasi. |
| Lifecycle WebSocket | [Player.connected dan close](../terminal/sonora/config/sonora_soloist.py) memasang callback GLib yang menangkap player. Menutup koneksi masih menyisakan handler terdaftar. | Lepaskan handler, tutup koneksi yang selesai setelah pembatalan, batalkan pekerjaan Soup dan lepaskan sesi pada penutupan backend. Jalur ini diuji dengan WebSocket nyata di loopback dan backend sintetis yang dihentikan paksa. |
| Lirik | [Daemon](../terminal/sonora/config/sonora_daemon.py) dulu menjadwalkan pemuatan setiap pergantian lagu meski semua panel menampilkan spektrum. Lirik lokal, cache Flatpak dan LRCLIB melalui jalur yang berbeda. | Klien menyatakan apakah lirik terlihat. Satu pekerjaan per trek dibagikan. Cache Spotify LRU memuat maksimal 16 hasil dan 1 MiB data terenkode. Hasil positif berlaku satu jam, 404 berlaku lima menit, dan respons 429/503 memakai jeda layanan. Prefetch tersedia dengan opt-in. |
| Artwork | [CoverRead](../terminal/sonora/config/sonora_catalog.py) memakai satu pembaca GIO aktif, buffer maksimal 8 MiB dan satu berkas sampul milik sesi. Artwork skala terminal memakai renderer yang sama dengan sebelumnya. | Pertahankan sampul asli untuk MPRIS. Ukur resolusi CDN dalam uji akun aktif sebelum mengubah ukuran unduhan. |
| IPC dan proses | [Klien daemon](../terminal/sonora/config/sonora_daemon.py) memiliki output maksimal 4 MiB per sambungan dan melewati frame wave saat output macet. Socket runtime bersama dilindungi oleh satu kunci direktori. | TUI membaca banyak pesan sekaligus, mengambil wave terbaru per batch sebelum menggambar. Guard parent-death berlaku pada helper discovery dan capture. Crash dan reconnect lokal diuji dengan socket dan proses tersendiri. |
| Cache audio, jaringan dan katalog | [Soloist](../terminal/sonora/config/sonora_soloist.py) memakai batas tetap 512 MB. [Katalog](../terminal/sonora/config/sonora_oauth.py) mengakses Web API atas permintaan dengan paginasi terbatas. Pembacaan cache lirik Flatpak dibatasi 1 MiB per entri. Jalur koreksi spasi desktop juga membatasi referensi hingga 4.096 baris. | Ekspos batas cache 100/128/256/512 MB dan jalur cache audio privat. Binary Soloist `2.0.0.40 --help` menyatakan minimum 100 MB. Konfigurasi cache tidak menyentuh jalur pairing, PKCE, token, atau setelan audio. |

## Arsitektur terbaru

```mermaid
flowchart LR
    P["TUI ncurses di tmux atau terminal"] -->|JSON per baris| D["Daemon GLib/GIO tanpa GUI"]
    R["CLI remote dan sleep timer"] -->|Soket Unix yang sama| D
    D --> M["MPRIS"]
    D --> G["GStreamer playbin atau Soloist resmi"]
    G --> O["Output PipeWire"]
    O --> W["Capture pasif dan FFT stereo"]
    W --> D
    D -->|Lirik dan spektrum berdasarkan langganan| P
```

Worker Rust memakai PipeWire native untuk mencari node output sesuai PID dan menangkap stereo S16LE pada 16 kHz. Ukuran jendela 2.048 sampel, Hann, penjumlahan daya kedua kanal, pembagian band logaritmik, tilt dan konstanta attack/decay mengikuti backend Python. Satu socket `SOCK_SEQPACKET` privat membawa permintaan frame dan hasil daya kumulatif. Worker menggabungkan pull yang menumpuk, mempertahankan jendela PCM terbaru, dan tidak menahan panel jika antrian output penuh. Session manager menerima target serial eksplisit tanpa fallback ke mikrofon atau sink default. Profil hanya mengubah jadwal animasi dan spectrum pull. [PipeWire Streams](https://docs.pipewire.org/devel/page_streams.html)

Soket dan daemon berhenti sekitar 1,2 detik setelah panel terakhir keluar ketika mode lanjut tidak sedang memutar. `--keep-playing` atau `--local --headless` mempertahankan sesi yang sedang memutar. TUI yang ditutup melepas langganan spektrum. Panel yang tetap terhubung dalam window tmux tersembunyi masih dihitung sebagai pelanggan karena fokus tmux tidak mengindikasikan apakah panel terlihat.

Eco, Balanced dan Performance bertarget 10/20/25 Hz untuk spektrum. Maskot memiliki jadwal untuk status memutar dan beristirahat. Pada mode `auto`, status baterai sysfs dibaca saat proses mulai. Perubahan sumber daya listrik berlaku saat sesi baru. Artwork, Rosé Pine, maskot, MPRIS, dan konfigurasi Ghostty/tmux menggunakan jalur yang sudah tersedia.

## Benchmark pendek

Intel N100 dengan 4 inti, RAM terdeteksi 7.151 MiB, kernel Linux 7.0.0-48, governor `powersave`, Python 3.14.4 dan PipeWire 1.6.2. Semua seri memakai panel tmux 47 × 28, WAV S16LE stereo 48 kHz dengan kanal berlawanan fase, LRC sintetis, serta null sink pada graph PipeWire privat. Tidak ada Ghostty atau perangkat audio fisik dalam seri ini. Bandingkan baseline dan kandidat pada [runner yang sama](../tests/sonora_perf.py). Masing-masing tiga ulangan bergantian dengan jendela pengukuran enam detik per skenario. Endurance lokal lain berjalan selama sebagian seri, dan host tetap menjalankan layanan pengguna.

Nilai **median / puncak teramati**. Memori merupakan jumlah per proses aplikasi dalam KiB. Puncak CPU adalah rerata enam detik tertinggi di antara tiga ulangan. Startup dingin berarti daemon baru dengan page cache OS yang tidak dikosongkan. Warm mengukur panel yang kembali saat daemon masih hidup. Waktu tampilan memiliki resolusi polling tmux sekitar 20 ms ditambah biaya IPC tmux.

| Metrik | Baseline | Kandidat Python | Kandidat Rust |
| --- | ---: | ---: | ---: |
| CPU offline, % satu inti | 1,83 / 2,16 | 1,83 / 1,99 | 1,82 / 1,83 |
| CPU lokal berhenti, % | 0,66 / 0,66 | 0,17 / 0,33 | 0,17 / 0,33 |
| CPU pause, % | 0,50 / 0,66 | 0,17 / 0,17 | 0,17 / 0,33 |
| CPU lirik saat memutar, % | 1,66 / 1,83 | 1,49 / 1,83 | 1,66 / 1,66 |
| CPU satu panel berspektrum, % | 5,97 / 6,64 | 4,99 / 5,97 | 4,15 / 4,15 |
| CPU dua panel berspektrum, % | 8,63 / 8,80 | 6,97 / 7,47 | 5,98 / 6,14 |
| PSS offline | 27.472 / 27.493 | 28.472 / 28.502 | 28.220 / 28.467 |
| PSS lokal berhenti | 37.859 / 37.958 | 38.409 / 38.524 | 37.625 / 38.520 |
| PSS memutar dengan lirik, setelah spektrum ditutup | 52.141 / 52.299 | 52.706 / 52.930 | 42.079 / 42.165 |
| PSS aktif dengan spektrum | 54.796 / 54.991 | 55.450 / 55.602 | 45.075 / 45.220 |
| USS aktif dengan spektrum | 49.562 / 49.752 | 50.158 / 50.348 | 39.624 / 39.816 |
| RSS aktif dengan spektrum | 95.278 / 95.288 | 95.974 / 96.008 | 83.532 / 83.944 |
| PSS aktif dua panel berspektrum | 63.096 / 63.337 | 64.020 / 64.137 | 53.634 / 53.747 |
| SwapPss aktif | 0 / 0 | 0 / 0 | 0 / 0 |
| Thread / proses satu panel berspektrum | 14 / 3 | 14 / 3 | 13 / 3 |
| FD satu panel berspektrum | 49 / 49 | 51 / 51 | 50 / 50 |
| Context switch per detik, satu panel berspektrum | 298,0 / 306,5 | 300,1 / 323,0 | 322,4 / 328,9 |
| Startup dingin, ms | 94,6 / 95,0 | 86,1 / 112,5 | 93,3 / 114,0 |
| Panel warm, ms | 88,9 / 90,9 | 87,6 / 91,8 | 88,1 / 90,3 |
| Inisialisasi pustaka lokal, ms | 750,1 / 768,3 | 791,4 / 796,7 | 792,1 / 794,2 |
| Tombol spektrum hingga bar pertama, ms | 393,4 / 396,0 | 414,2 / 421,1 | 356,2 / 374,3 |
| Spasi hingga teks Dijeda, ms | 39,0 / 41,5 | 37,1 / 39,3 | 37,4 / 38,5 |

Dalam skenario satu panel berspektrum, median CPU TUI menjadi 1,99% → 1,16% → 1,00%. Daemon menjadi 3,48% → 3,49% → 2,32%. Helpers capture memakai 0,50% → 0,50% → 0,66%. Biaya tmux terpisah sekitar 0,17–0,33% dan 1,4 MiB PSS. Median context switch naik pada jalur Rust yang memakai IPC pull antardua proses. CPU wakeup belum terukur karena kernel membatasi `perf_event_open`; context switch adalah metrik terpisah.

I/O storage proses aplikasi teramati 0 byte pada jendela spektrum pendek. Berkas WAV dapat dilayani lewat page cache. Jaringan eksternal dan pemakaian cache Spotify tidak diukur pada fixture ini. Kolom `ERR` pada sampel graph menunjukkan nol untuk playback, sink dan capture di sembilan ulangan aktif. Stream playback bernegosiasi S16LE 2 kanal pada 48 kHz di ketiga varian. Stream monitor tetap 16 kHz. `ERR` menggabungkan xrun dan error PipeWire. Latensi tombol di tabel tidak mengukur latensi fisik DAC atau respons spektrum dari perubahan PCM yang sudah berjalan. [Manual pw-top](https://docs.pipewire.org/page_man_pw-top_1.html)

### Konfirmasi branch dan profil

Seri tambahan tiga pengulangan enam detik pada build dengan buffer penerima reusable memberi CPU satu panel berspektrum 5,98 / 6,48% pada baseline dan 3,82 / 3,82% pada kandidat Rust. PSS aktif pada seri tersebut 51.308 / 51.325 KiB dan 43.998 / 44.092 KiB. CPU dua panel 8,47 / 8,96% dan 5,80 / 5,96%. Seri ini berjalan bergantian, dengan probe endurance privat aktif di latar.

Pada seri terpisah, tiga ulangan empat detik per profil, lirik sebelum visualizer dimuat memberi CPU 2,49 / 2,49% dan PSS 39.126 / 39.528 KiB pada baseline. Kandidat Balanced memberi 1,98 / 2,24% dan 40.299 / 40.427 KiB. Penghematan RAM worker Rust terlihat setelah visualizer digunakan.

| Profil dengan Rust | CPU satu panel, % | CPU dua panel, % | Tombol spektrum hingga bar pertama, ms |
| --- | ---: | ---: | ---: |
| Eco | 2,73 / 2,73 | 4,72 / 4,95 | 413,9 / 536,0 |
| Balanced | 3,48 / 4,23 | 6,22 / 6,45 | 328,1 / 329,5 |
| Performance | 4,48 / 4,72 | 6,97 / 7,21 | 309,9 / 331,2 |

### Ghostty dan tmux

`--ghostty` menempelkan Ghostty 1.4.0 ke tmux melalui Xvfb dengan OpenGL software, artwork fixture dari repo, dan D-Bus privat tanpa aktivasi layanan. Tiga ulangan bergantian dengan tiga detik per skenario. CPU adalah persentase satu inti dan PSS memakai KiB. Biaya software renderer di bawah hanya berlaku pada lingkungan Xvfb ini.

| Komponen, satu panel berspektrum | PSS baseline | PSS kandidat Rust | CPU baseline | CPU kandidat Rust |
| --- | ---: | ---: | ---: | ---: |
| Grup aplikasi | 50.588 / 50.738 | 43.420 / 43.499 | 5,27 / 5,57 | 3,59 / 3,96 |
| Daemon | 36.939 / 37.081 | 29.008 / 29.059 | 2,96 / 3,60 | 1,98 / 2,31 |
| TUI | 11.135 / 11.150 | 11.460 / 11.465 | 1,64 / 1,65 | 0,99 / 0,99 |
| Helper visualizer | 2.518 / 2.533 | 2.949 / 2.985 | 0,33 / 0,66 | 0,65 / 0,66 |
| tmux, server dan klien | 2.864 / 2.987 | 2.941 / 2.986 | 0,66 / 0,66 | 0,33 / 0,66 |
| Ghostty | 251.808 / 252.113 | 251.875 / 252.000 | 60,89 / 82,23 | 53,87 / 56,16 |
| Xvfb | 26.825 / 26.840 | 26.790 / 26.857 | 1,32 / 1,64 | 1,32 / 1,32 |

## Endurance dan memori

Satu putaran 30 menit per varian, berganti trek tiap lima detik. Baseline 1.761 sampel dan kandidat Rust 1.760 sampel. Tiap versi melepas proses aplikasi, soket dan stream setelah panel menutup dan sesi dijeda. Jendela pengujian sebagian bertumpuk, kondisi swap dan pembagian halaman pustaka berubah. Kesimpulan endurance memakai tren masing-masing proses.

| Nilai teramati, KiB | Baseline awal / akhir | Kandidat Rust awal / akhir |
| --- | ---: | ---: |
| PSS grup | 60.376 / 35.192 | 45.326 / 51.074 |
| SwapPss grup | 0 / 28.056 | 0 / 0 |
| PSS + SwapPss grup | 60.376 / 63.248 | 45.326 / 51.074 |
| USS grup | 55.988 / 30.032 | 40.112 / 45.952 |
| Pss_Anon daemon | 32.316 / 19.592 | 26.056 / 32.772 |
| FD daemon median / puncak | 21 / 22 | 21 / 22 |

Pada baseline, pergeseran ke swap menjelaskan sebagian besar turunnya PSS residen. Pada kandidat, PSS anonim daemon masih bertambah selama pergantian musik. FD, thread dan jumlah proses stabil dalam sampel. `Pss_File` mencakup halaman file-backed yang dapat direklamasi dan berubah selama sesi; `Pss_Shmem` memisahkan bagian shared memory. Pengukuran ini menunjukkan retensi halaman anonim saat track churn tanpa menetapkan adanya leak Python atau kebocoran permanen di GStreamer, GLib, TLS, atau Soloist. [Jejak Spotify 30 menit terdahulu](sonora-spotify.md#sesi-30-menit)

Probe GStreamer terisolasi berlangsung 600 detik dengan 120 pergantian trek dan `tracemalloc`. Pss_Anon naik 26.752 → 27.512 KiB. `gc.collect()` membebaskan sekitar 13 KiB heap Python tanpa mengubah USS teramati; `malloc_trim(0)` kemudian mengembalikan 656 KiB USS. FD selama pemutaran bertahan di 15 dan menjadi 6 setelah Player dilepas. Probe menunjukkan sebagian retensi dapat direklamasi oleh allocator. Pertumbuhan anonim daemon penuh masih lebih besar daripada probe Player terisolasi. Tiga ulangan buffer artwork sintetis memberi median kenaikan USS sekitar 1,35 MiB di kedua versi setelah 61 unduhan in-memory. Uji ini mencakup callback GIO dan alokasi gambar; koneksi TLS produksi tetap di luar cakupan.

Pada build akhir, dua putaran lokal 30 menit memakai pergantian trek sekitar lima detik. Tanpa visualizer, Pss_Anon daemon naik 26.500 → 27.464 KiB dan CPU grup 2,00% satu inti. Dengan Rust aktif, Pss_Anon daemon naik 26.516 → 32.856 KiB dan CPU grup 4,34%. Kedua putaran mencatat SwapPss nol. FD daemon berpuncak di 21 dan 22. Capture Rust hadir pada semua 1.745 sampel putaran spektrum; putaran lirik mengamati nol proses visualizer pada 1.753 sampel. Kenaikan pada jalur spektrum tetap muncul setelah buffer penerima dipakai ulang.

Instrumentasi tambahan selama sepuluh menit pada salinan daemon di fixture mengikuti pemutaran dan capture aktif. Pss_Anon naik 29.652 → 34.500 KiB, dengan heap Python terjejak 2.599.811 → 2.708.290 byte. `gc.collect()` membebaskan sekitar 39 KB heap Python dan USS teramati bertahan. `malloc_trim(0)` lalu mengembalikan 3.140 KiB USS. Sebagian besar kenaikan dalam probe ini berupa halaman yang dapat dikembalikan oleh allocator. Sumber retensi yang tersisa memerlukan profil alokasi native. Daur ulang worker capture tiap pergantian node lokal, pengolahan frame, dan IPC spektrum masih berjalan dalam eksperimen yang sama.

Perubahan akhir pada penerima frame Rust memakai satu buffer paket. Mikrobenchmark tiga batch, masing-masing 4.000 pasangan lebar 14 dan 26, memakai median 36,42 → 20,56 µs per pasangan dan puncak heap Python teramati 68.256 → 3.008 byte. Seri pendek proses dan putaran 30 menit dilakukan sebelum perubahan kecil ini.

### Dua jam

Kedua putaran selesai dalam 7.200 detik dengan pergantian trek sekitar lima detik. Baseline merekam 6.992 sampel dan kandidat Rust 6.996 sampel. Helper yang dipilih hadir pada seluruh sampel masing-masing versi. Kedua putaran melepas soket, stream, dan proses aplikasi setelah pengujian. Putaran Rust dua jam memakai versi worker sebelum optimasi buffer penerima. Putaran 30 menit build akhir memverifikasi optimasi buffer dan cleanup pada kode terbaru.

| Metrik dua jam | Baseline | Kandidat Rust |
| --- | ---: | ---: |
| PSS grup median / maksimum, KiB | 63.534 / 68.539 | 51.521 / 53.758 |
| USS grup median / maksimum, KiB | 59.468 / 64.772 | 47.308 / 50.184 |
| RSS grup median / maksimum, KiB | 105.260 / 105.680 | 91.208 / 91.568 |
| SwapPss grup median / maksimum, KiB | 0 / 0 | 0 / 0 |
| CPU grup rata-rata, % satu inti | 6,28 | 4,42 |
| Context switch grup per detik | 253,40 | 266,36 |
| FD grup median / maksimum | 49 / 50 | 50 / 51 |
| Thread / proses median grup | 14 / 3 | 14 / 3 |
| I/O baca storage teramati, byte | 188.416 | 16.384 |
| Pss_Anon daemon awal / menit 60 / akhir, KiB | 32.340 / 39.996 / 40.148 | 26.396 / 33.936 / 34.104 |

Selama jam kedua Pss_Anon daemon bertambah 152 KiB pada baseline dan 168 KiB pada kandidat. Kenaikan pada jam pertama lebih besar. PSS grup juga dipengaruhi perubahan porsi file-backed saat proses lain berhenti. Putaran endurance berlangsung sebagian bersamaan; penghematan CPU dan memori dinilai dari ulangan pendek yang dijalankan bergantian. Endurance enam jam dan target resource Spotify live masih memerlukan pengujian.

![Kurva memori dua jam, paging baseline, dan perbandingan PSS anonim dengan serta tanpa visualizer](previews/sonora-endurance.png)

Kurva memakai median pengamatan per menit. Panel atas berasal dari putaran dua jam. Panel bawah kiri menunjukkan perpindahan halaman ke swap pada putaran baseline 30 menit. Panel bawah kanan memakai dua putaran 30 menit build akhir. [Sampel mentah dan ringkasan endurance](previews/sonora-endurance-data.zip)

## Validasi dan batas pengukuran

- Smoke GStreamer memeriksa lirik LRC, pemilihan playlist, spektrum, MPRIS, klien bersamaan, remote, sleep timer, mulai tanpa TUI, pemutaran lanjutan setelah panel tutup, dan cleanup. TUI Eco + Rust lulus resize, crash daemon, reconnect, dan cleanup. Tes RSS/USS tambahan mengisolasi antrean dan parser di fixture.
- [Fixture Soloist](../tests/sonora_soloist_lifecycle.py) menutup WebSocket dan membunuh proses backend pada dua sesi terpisah. Listener pengganti berhasil divalidasi sesuai PID; kedua sesi melepas proses dan soket. Ini menguji control plane loopback. Spotify produksi, gangguan WAN, codec provider, penggunaan cache audio aktual dan recovery audio yang sedang ditransmisikan memerlukan akun dan sesi uji terpisah.
- `--remote diagnostics` diuji pada null sink untuk format, sample rate, kanal, sink, periode buffer dan counter xrun/error. Periode buffer dihitung dari quantum dibagi rate. Uji pemulihan lokal mengembalikan posisi dan lagu setelah daemon keluar. Statistik opt-in diuji setelah pemutaran, jeda dan restart.
- Suite penuh lulus 79 tes dalam namespace PID privat. Dua eksekusi suite di host menemui race `ProcessLookupError` pada tes timeout proses Pinfetch. Tes Pinfetch itu lulus dalam tiga ulangan mandiri pada baseline, dan suite baseline 64/64 lulus. Modul Pinfetch berada di luar perubahan ini.
- Unit DSP Rust memvalidasi ring wrap, FFT stereo berlawanan fase dan lokasi puncak. Tes Python membandingkan smoothing dan posisi band Rust/Python. Tes rendering membandingkan sel render incremental dengan repaint referensi.
- Existing binary Soloist pada host tetap menjalankan sesi pengguna. Tidak ada katalog, profil Flatpak, pairing atau token yang dipakai pengujian baru. Isolasi aktual untuk fixture Soloist dapat dijalankan dengan `bwrap --unshare-pid --unshare-net --ro-bind / / --bind /tmp /tmp --proc /proc --dev-bind /dev /dev --die-with-parent dbus-run-session -- /usr/bin/python3 tests/sonora_soloist_lifecycle.py`.
- Reproduksi seri pendek dengan `/usr/bin/python3 tests/sonora_perf.py --repo /jalur/checkout --seconds 6 --audio-graph`. Tambahkan `--native /jalur/sonora-wave` untuk mewajibkan helper Rust. Untuk endurance tambahkan `--seconds 1800 --endurance /jalur/sampel.jsonl`. Uji tambahan tersedia lewat `--resize-check` dan `--crash-check`. Runner membuat null sink privat. Probe allocator GStreamer dapat diulang dengan `SONORA_MEMORY_SECONDS=600 bash tests/sonora_local_smoke.sh`.

## Urutan evaluasi berikutnya

1. Visualizer Rust sudah memenuhi syarat penghematan RAM dan CPU lokal untuk tersedia sebagai opsi. Ukur lagi dengan Soloist live, termasuk spektrum stereo, jeda flush track, konsumsi cache, dan xrun perangkat fisik.
2. Pertahankan ncurses selama bagian rendering yang tersisa masih kecil. Evaluasi Ratatui dan Crossterm jika profiling Ghostty atau banyak panel menunjukkan biaya lebih besar. Ulangi uji artwork, Unicode, resize, dan hit targets.
3. Pertahankan IPC Unix JSON selama latensi dan biaya per panel kecil. Pertimbangkan Serde untuk payload yang terbukti dominan. Catat backpressure dan latency pada panel tersuspensi sebelum mengganti format wire.
4. Pertahankan loop GLib untuk berbagi callback MPRIS, GStreamer dan Soup. Ukur biaya MPRIS/IPC secara terisolasi sebelum menambah zbus atau Tokio.
5. Isolasi retensi jalur playback dan jalankan endurance produksi. Pada profil terpisah, ukur artwork, LRCLIB, TLS dan GStreamer. Pembatalan lirik memutus soket HTTP yang sudah terbentuk saat trek berganti atau pelanggan terakhir melepas lirik. DNS dan pembentukan koneksi masih mengikuti timeout resolver dan soket. [Gio.Cancellable](https://docs.gtk.org/gio/method.Cancellable.connect.html) Checkpoint lokal dan statistik opsional menyimpan data SQLite secara lokal. Last.fm dan unit systemd menjadi tahap terpisah setelah lifecycle tervalidasi pada sesi panjang.

## Rollback

Hentikan playback, tutup panel dan tunggu soket sesi dilepas. Untuk rollback visualizer saja, hapus berkas `native-wave` atau variabel `SONORA_NATIVE_WAVE` lalu mulai sesi baru. Untuk rollback kode, gunakan checkout terpisah:

```sh
git worktree add --detach ../sonora-sebelum-audit 2516cc4
(cd ../sonora-sebelum-audit && ./restore.py --only sonora --runtime-only)
git worktree remove ../sonora-sebelum-audit
```

Data Soloist, folder pairing, cache Flatpak dan keyring tetap berada di direktori pengguna. Statistik baru dapat dibaca kembali saat memasang versi baru. Installer runtime tidak menimpa konfigurasi Ghostty, tmux atau profil aplikasi.
