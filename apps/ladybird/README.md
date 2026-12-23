# Ladybird Rosé Pine

![Tab baru Ladybird dengan kucing Pinfetch dan kota di tepi teluk](preview.png)

Tab baru mengikuti tema Moon atau Mist dan motif Seigaiha, Kontur atau polos dari Ghostty. Tanpa konfigurasi Ghostty, halaman memakai Moon dan Seigaiha. Kota dan kucing berasal dari [Kota](../../terminal/kota/) dan [Pinfetch](../../terminal/pinfetch/). Semua gambar tersedia secara lokal.

## Instalasi dan pembaruan APT

Pasang Ladybird dari [kanal paket resmi](https://ladybird.org/download/#linux). Dari akar repo:

```sh
sudo apt install g++ pkg-config qt6-base-dev qt6-base-dev-tools
./restore.py --only ladybird ramtop
~/.local/bin/ladybird-controls check
~/.local/bin/ladybird-rose apply
~/.local/bin/ladybird-controls apply
```

Uji dengan menjalankan `~/.local/share/ladybird-rose/controls/run --temporary-profile` sebelum mengaktifkan peluncur harian. Tutup browser sebelum berganti peluncur agar proses baru tidak diteruskan ke jendela lama. Untuk SDK Ubuntu yang diekstrak ke direktori pengguna, misalnya setelah `apt download qt6-base-dev qt6-base-dev-tools` dan `dpkg-deb -x`, set `ROSE_QT_SDK` ke direktori tempat kedua paket diekstrak saat menjalankan `ladybird-controls check`.

Peluncur selalu memakai `/usr/bin/ladybird`. Ia mendeteksi perubahan pada executable, Hub, pustaka Qt yang digunakan, dan cache linker saat browser dibuka. Pemeriksa membaca versi dari biner dan QtCore, menyimpan plugin sesuai sumber dan runtime Qt, lalu menguji pemuatan plugin serta kontrak widget dan menu native dengan profil terpisah. Pembaruan browser tanpa perubahan ABI dapat memakai kembali plugin yang sudah dikompilasi setelah diuji ulang. Jika build atau pemeriksaan gagal, peluncur menjalankan browser APT secara langsung. Jalankan kembali `ladybird-controls check` setelah memperbaiki dependensi. Tidak ada layanan pemantau pembaruan.

Installer menjaga pengaturan semua profil. Untuk profil baru, pilih `http://127.0.0.1:27461/` sebagai tab baru, Lavender sebagai aksen, dan 30 menit sebagai waktu pelepasan tab latar melalui pengaturan native Ladybird. Profil harian yang sudah memakai pengaturan itu dapat langsung menggunakannya. Systemd menjalankan layanan singkat saat sambungan tiba di loopback dan memperbarui halaman saat tema atau motif Ghostty berubah.

Hasil migrasi tersedia di [catatan 2026.52.0](MIGRATION-2026.52.md). Inventaris dan investigasi versi sebelumnya tersedia di [PATCHES.md](PATCHES.md) dan [PROGRESS.md](PROGRESS.md).

## Tombol jendela ala macOS

![Ikon saat kursor berada di atas tombol](controls-hover.png)

Tombol merah menutup jendela, kuning meminimalkan, dan hijau memperbesar atau mengembalikan ukuran. Plugin Qt memakai aksi bawaan Ladybird. Posisi kiri atas diuji dengan tab vertikal dan dekorasi jendela bawaan Ladybird.

Aktivasi tombol bersifat opsional. Perintah `ladybird-controls apply` membuat peluncur pengguna dari berkas desktop Ladybird di mesin tujuan. Tutup semua jendela dan buka kembali dari menu aplikasi atau perintah `ladybird`. Menjalankan biner di `/opt` secara langsung melewati plugin.

Di sidebar penuh, ikon kucing mengikuti slot tombol unduhan ke bagian bawah sidebar. Saat dekorasi sisi klien aktif, font dan tema browser tetap mengikuti preferensi Ladybird dan desktop.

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
- Klik kanan kucing untuk melihat total PSS dan jumlah proses Ladybird di akun Linux yang sama. Profil khusus AlpacaGPT dihitung terpisah oleh RAMtop. Pilih **Atur hibernasi otomatis** untuk membuka pengaturan Memory pada profil yang sedang digunakan.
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

Plugin menunggu dua pembacaan berurutan di tingkat yang sama dan mencoba paling banyak satu tab setiap 30 detik. Saat RAM pulih, batas naik kembali pada 13% dan 23% agar fluktuasi kecil tidak sering mengubah mode. Jika waktu bawaan lebih pendek, Ladybird tetap mengaturnya. Nilai nol dan profil sementara menonaktifkan percepatan ini. Profil bernama dan profil dengan lokasi eksplisit memakai pengaturannya sendiri. Pilihan tersimpan di `~/.config/ladybird-rose/controls.ini`. Pengaturan profil browser tidak diubah.

Plugin memakai aksi **Unload Tab** untuk satu tab latar yang lolos pemeriksaan Ladybird. Tab aktif, tab bersemat, tab dengan perubahan yang terdeteksi dan aksi yang akan melepas beberapa tab sekaligus dilewati. Jika indikator suara, mikrofon, kamera atau lokasi terdeteksi, plugin menunda hibernasi adaptif di semua jendela. [Mekanisme bawaan Ladybird](https://github.com/LadybirdBrowser/ladybird/blob/2026.51.0/Libraries/LibWebView/TabDiscarder.cpp) tetap berjalan secara terpisah, termasuk saat memori kritis. Untuk pekerjaan latar yang harus terus berjalan, sematkan tab.

### Penanda tidur

Bulan sabit dan bintang muncul pada ikon tab yang belum dimuat atau sudah dilepas, termasuk saat bilah vertikal diciutkan. Pilih tab untuk memuat halaman dan mengembalikan ikon situs. Penanda tetap berfungsi jika mode adaptif dimatikan. [Lihat hasil uji](benchmark.md#hibernasi-adaptif).

## Rollback dan pencopotan

- `ladybird-controls rollback` mengembalikan peluncur yang tersimpan saat aktivasi. Tutup dan buka kembali browser.
- `ladybird-controls uninstall` juga menghapus plugin hasil build, cache validasi, dan modul peluncur yang dipasang di direktori pengguna.
- Layanan tab baru berdiri sendiri. Untuk menonaktifkannya, ubah pilihan tab baru lewat pengaturan native Ladybird, lalu jalankan `ladybird-rose rollback`. Installer tidak menyunting profil.
