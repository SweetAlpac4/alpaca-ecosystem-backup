# Ladybird Rosé Pine

![Tab baru Ladybird dengan kucing Pinfetch dan kota di tepi teluk](preview.png)

Tab baru mengikuti tema Moon atau Mist dan motif Seigaiha, Kontur atau polos dari Ghostty. Tanpa konfigurasi Ghostty, halaman memakai Moon dan Seigaiha. Kota dan kucing berasal dari [Kota](../../terminal/kota/) dan [Pinfetch](../../terminal/pinfetch/). Semua gambar tersedia secara lokal.

## Pindah laptop

Pasang Ladybird dan buka sekali untuk membuat profil `default`. Tutup semua jendela Ladybird. Dari direktori utama repo, jalankan sebagai pengguna biasa.

```sh
./restore.py --only ladybird
~/.local/bin/ladybird-rose apply
~/.local/bin/ladybird-controls apply
~/.local/bin/ladybird-rose status
~/.local/bin/ladybird-controls status
```

Gunakan `./restore.py --only ghostty ladybird` untuk membawa konfigurasi Ghostty juga. Lihat [kebutuhan sistem](../../REQUIREMENTS.md#ladybird).

## Pembaruan Ladybird

Gunakan [kanal paket resmi Ladybird](https://ladybird.org/download/#linux) untuk memperbarui browser. Pada Ubuntu dengan repo Ladybird terpasang, jalankan `sudo apt update` dan `sudo apt install --only-upgrade ladybird`. Modul tema dapat dipulihkan secara terpisah.

Peluncur juga mendukung paket DEB resmi yang diekstrak ke direktori pengguna. Ekstrak paket dengan `dpkg-deb -x`, simpan seluruh direktori hasil ekstraksi `opt/ladybird` di `~/.local/opt/`, lalu pastikan binernya bisa diakses di `~/.local/opt/ladybird/bin/ladybird`. Peluncur tema memakai biner itu jika tersedia. Untuk kembali mengikuti pembaruan APT, pindahkan direktori atau tautan pengguna tersebut. Jalankan `ladybird --version` untuk memeriksa versi yang dipakai peluncur. Versi yang diuji adalah [2026.51.1](https://github.com/LadybirdBrowser/ladybird/releases/tag/2026.51.1).

Pemulihan hanya menyalin berkas tema, peluncur dan unit systemd. Perintah `apply` mengatur aksen Lavender, alamat tab baru, dan pelepasan tab latar setelah 30 menit. Tab yang dilepas dimuat ulang saat dipilih. Profil, riwayat dan akun browser tetap di laptop masing-masing.

Systemd menerima permintaan di `127.0.0.1:27461`. Setiap permintaan menjalankan proses singkat untuk mengirim halaman lokal. Ladybird bisa berbagi perender antartab baru. [Hasil pengujian RAM dan CPU](benchmark.md) mencakup satu, tiga dan lima tab.

Untuk pengembangan engine dan pengujian alpaca.web.id, lihat [baseline rendering](BENCHMARK.md), [temuan kompatibilitas](RENDERING_ISSUES.md), [inventaris kustomisasi dan jalur build](PATCHES.md), serta [checkpoint](PROGRESS.md).

## Tombol jendela ala macOS

![Ikon saat kursor berada di atas tombol](controls-hover.png)

Tombol merah menutup jendela, kuning meminimalkan, dan hijau memperbesar atau mengembalikan ukuran. Plugin Qt memakai aksi bawaan Ladybird. Posisi kiri atas diuji dengan tab vertikal dan dekorasi jendela bawaan Ladybird.

Aktivasi tombol bersifat opsional. Perintah `ladybird-controls apply` membuat peluncur pengguna dari berkas desktop Ladybird di mesin tujuan. Tutup semua jendela dan buka kembali dari menu aplikasi atau perintah `ladybird`. Menjalankan biner di `/opt` secara langsung melewati plugin.

Jika arsitektur atau versi Qt berbeda, ikuti [petunjuk kompilasi](../../REQUIREMENTS.md#ladybird) sebelum mengaktifkan tombol. Pemulihan memperbarui plugin bawaan versi sebelumnya dan mempertahankan hasil kompilasi lokal. Jalankan `build.sh` untuk memperbarui hasil kompilasi sendiri.

## ChatGPT web

Peluncur `ladybird` memuat [ekstensi lokal](controls/chatgpt/) lewat `--load-extension` saat profil pertama kali dibuka. Tutup semua jendela Ladybird lalu buka lagi dari menu atau perintah `ladybird`. Ekstensi hanya cocok dengan halaman utama `https://chatgpt.com/*` di luar iframe. Tidak ada layanan latar, salinan percakapan atau permintaan jaringan dari ekstensi.

Di dalam `main`, ekstensi mengenali penanda giliran dan peran pesan. Setelah pengukuran awal, IntersectionObserver mempertahankan tinggi pesan di luar layar dan menyembunyikan elemen anaknya dengan `display: none`. Simpul DOM tetap milik halaman. Area pramuat 120 piksel berlaku di tepi viewport dan bisa terpotong oleh panel gulir. Dalam pesan yang panjang, tabel, kode dan rumus blok di luar layar memakai `content-visibility: hidden`. Elemen dengan fokus, seleksi atau media dikecualikan dari penyembunyian.

Pembaruan struktur digabung selama 80 ms. Penambahan teks biasa tidak memicu pemindaian ekstensi. Situs tetap mengatur pengiriman token dan laju pembaruan jawaban yang terlihat. Saat obrolan diganti, ekstensi melepas pengamat dan referensi ke elemen yang sudah dicabut. Pengumpulan sampah JavaScript tetap dikelola Ladybird. Perubahan lebar atau isi selama pesan disembunyikan bisa menggeser posisi ketika pesan ditampilkan kembali.

- Saat pesan pertama kali terdeteksi dan setiap kali mode berubah, indikator di atas halaman muncul selama 4,5 detik. Angka saat aktif menunjukkan berapa pesan yang dilewati dari seluruh pesan yang dikenali saat itu. Angka ini bisa berbeda dari jumlah pesan dalam riwayat akun.
- **Alt+Shift+V** menjeda atau mengaktifkan ulang virtualisasi pada halaman tersebut. Klik isi percakapan dahulu agar fokus berada di halaman. Jeda sebelum pencarian seluruh halaman, seleksi panjang atau penggunaan pembaca layar. Jika halaman menerima Ctrl+F, ekstensi juga menjeda otomatis.
- Untuk satu sesi tanpa ekstensi, keluar penuh lalu jalankan `LADYBIRD_CHATGPT=0 ladybird`. Tombol jendela dan hibernasi tetap tersedia.
- Dari akar repo, jalankan `python3 -B tests/test_ladybird_chatgpt.py` dengan Ladybird dan Pillow. Uji memakai dua profil sementara dan konten sintetis. [Hasil dan batas pengukuran](benchmark.md#chatgpt-web).

## RAMtop dan hibernasi tab

Pulihkan kedua modul dengan `./restore.py --only ladybird ramtop` lalu ikuti langkah aktivasi di atas. Plugin menambahkan ikon kucing di sebelah kanan bilah alamat jika `~/.local/bin/ramtop` tersedia. Tutup semua jendela dan buka ulang Ladybird setelah memperbarui plugin.

- Klik kucing untuk membuka [RAMtop](../ramtop/). Tekan `F5` di RAMtop untuk memperbarui daftar aplikasi.
- Klik kanan kucing untuk melihat total PSS dan jumlah proses Ladybird di akun Linux yang sama. Profil khusus AlpacaGPT dihitung terpisah oleh RAMtop. Pilih **Atur hibernasi otomatis** untuk membuka pengaturan Memory pada profil default.
- Klik kanan tab latar dan pilih **Hibernasi Tab**. Ini memakai aksi **Unload Tab** bawaan. Tab tetap ada dan dimuat ulang saat dipilih. Simpan isian penting sebelum hibernasi manual.
- Jika muncul **Hibernasi Tab…**, klik untuk melihat pilihan saat Ladybird memblokir hibernasi. Buka situs berbeda di jendela yang sama lalu coba lagi. Jika halaman pernah menerima ketikan, simpan draf sebelum memuat ulang. Setelah halaman selesai dimuat, klik kanan lagi dan periksa jumlah tab yang akan dihibernasikan.

Ladybird memeriksa [perubahan halaman dan proses bersama](https://github.com/LadybirdBrowser/ladybird/blob/2026.51.0/Libraries/LibWebView/ViewImplementation.cpp#L790-L958). Satu proses dapat melayani beberapa tab di situs yang sama. Hibernasi manual bisa melepas seluruh kelompok tersebut sekaligus. Plugin mempertahankan pemeriksaan bawaan dan menampilkan jumlah tab lain yang ikut dilepas.

### Hibernasi adaptif

Klik kanan kucing untuk melihat batas waktu dan mengaktifkan atau menonaktifkan **Hibernasi adaptif**. Pilihan ini aktif secara default. Plugin membaca `MemAvailable` dan `MemTotal` dari `/proc/meminfo` setiap 30 detik selama ada tab latar yang masih dimuat. Semua jendela berbagi satu timer. Tidak ada daemon tambahan.

| RAM tersedia saat menurun | Batas waktu tab latar untuk tema ini |
|---|---|
| Di atas 20% | 30 menit sesuai pengaturan Ladybird |
| Di atas 10% hingga 20% | 15 menit |
| 10% atau kurang | 5 menit |

Plugin menunggu dua pembacaan berurutan di tingkat yang sama dan mencoba paling banyak satu tab setiap 30 detik. Saat RAM pulih, batas naik kembali pada 13% dan 23% agar fluktuasi kecil tidak sering mengubah mode. Jika waktu bawaan lebih pendek, Ladybird tetap mengaturnya. Nilai nol, profil sementara dan peluncuran dengan `--profile` menonaktifkan percepatan ini. Pilihan tersimpan di `~/.config/ladybird-rose/controls.ini`. Pengaturan profil browser tidak diubah.

Plugin memakai aksi **Unload Tab** untuk satu tab latar yang lolos pemeriksaan Ladybird. Tab aktif, tab bersemat, tab dengan perubahan yang terdeteksi dan aksi yang akan melepas beberapa tab sekaligus dilewati. Jika indikator suara, mikrofon, kamera atau lokasi terdeteksi, plugin menunda hibernasi adaptif di semua jendela. [Mekanisme bawaan Ladybird](https://github.com/LadybirdBrowser/ladybird/blob/2026.51.0/Libraries/LibWebView/TabDiscarder.cpp) tetap berjalan secara terpisah, termasuk saat memori kritis. Untuk pekerjaan latar yang harus terus berjalan, sematkan tab.

### Penanda tidur

Bulan sabit dan bintang muncul pada ikon tab yang belum dimuat atau sudah dilepas, termasuk saat bilah vertikal diciutkan. Pilih tab untuk memuat halaman dan mengembalikan ikon situs. Penanda tetap berfungsi jika mode adaptif dimatikan. [Lihat hasil uji](benchmark.md#hibernasi-adaptif).

## Kembali ke pengaturan awal

Untuk mengembalikan tombol asli, jalankan `~/.local/bin/ladybird-controls rollback` lalu buka ulang Ladybird. Tema tab baru tetap aktif.

Tutup Ladybird dan jalankan `~/.local/bin/ladybird-rose rollback`. Perintah ini menonaktifkan unit tema dan mengembalikan tiga nilai dari `~/.local/state/ladybird-rose/original.json` selama nilainya masih sesuai dengan tema. Perubahan manual lain tetap tersimpan.
