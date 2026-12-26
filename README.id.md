# SeruTeX

Menulis skripsi, tesis, atau disertasi dengan LaTeX di komputer sendiri. Gratis, tanpa internet, tanpa akun, tanpa batas
waktu kompilasi. Berkas di kiri, tulisan di tengah, PDF di kanan.

*Menulis tesis jadi lebih seru. Oleh Coretan Kaki.* | [English](README.md)

![Editor SeruTeX: berkas, tulisan LaTeX, dan PDF berdampingan](docs/screenshot.png)

## Mulai

1. Pasang Python dan LaTeX: [docs/INSTALL.md](docs/INSTALL.md).
2. Unduh repo ini (**Code > Download ZIP**, lalu ekstrak) atau clone.
3. Klik dua kali `start-windows.bat` atau `start-mac.command`. Di Linux, jalankan `./start-linux.sh`.

Browser akan terbuka. Mulai dari templat, atau impor zip sumber proyek Anda dari Overleaf. Tombol di kanan atas mengganti
bahasa.

## Yang bisa dilakukan

| Keperluan | Gunakan |
|---|---|
| Mengerjakan tesis panjang dengan cepat | **Bab ini saja**: hanya bab yang terbuka yang dikompilasi, nomor tetap benar |
| Memahami pesan error | **Masalah**: tiap error disertai baris, penjelasan, dan biasanya penyebabnya |
| Menunjukkan perubahan ke pembimbing | **Versi > Bandingkan**, lalu **PDF dengan tanda perubahan** |
| Memberi komentar | **Sisipkan > Komentar** dan **Komentar**. Tersimpan di berkas, tidak ikut tercetak |
| Pembimbing memakai Word | **Bagikan > Salinan Word** |
| Kembali ke tulisan lama | **Versi**. Teks juga tersimpan otomatis, paling sering tiap setengah jam, selama Anda bekerja |
| Menambah referensi | **Sisipkan > Referensi lewat DOI**, atau ekspor `references.bib` dari Zotero |
| Membuat tabel | **Sisipkan > Tabel dari Excel**: tempel selnya |
| Menambah gambar | Seret ke daftar berkas, atau tempel di tulisan |
| Mencari kata di semua bab | **Cari** |
| Melihat yang masih kurang | **Periksa tesis** |
| Menulis berdua | **Sinkron**, lewat repo GitHub privat milik Anda |

Belum bisa: dua orang mengetik di berkas yang sama pada saat bersamaan. Untuk itu, pakai VS Code dengan Live Share.

## Templat

| Nama | Untuk | Pengaturan utama |
|---|---|---|
| `id-skripsi` | S1 | A4, margin kiri 4 cm dan lainnya 3 cm, spasi 1,5, BAB I, halaman pengesahan |
| `id-tesis` | S2 | Sama, dengan dewan penguji lebih banyak |
| `id-disertasi` | S3 | Sama, dengan promotor dan ko-promotor |
| `uk`, `uea` | Inggris; University of East Anglia (tidak resmi) | A4, spasi 1,5 |
| `us` | Amerika Serikat | Kertas Letter, margin 1 inci, spasi 2 |
| `au` | Australia | A4, pernyataan orisinalitas |

Aturan tiap kampus berbeda dan bisa berubah. Bandingkan PDF pertama dengan buku pedoman kampus Anda. Untuk menambah
kampus, lihat [docs/ADD_A_TEMPLATE.md](docs/ADD_A_TEMPLATE.md).

## Yang perlu diisi

| Berkas | Isi |
|---|---|
| `info.tex` | Judul, nama, NIM, pembimbing, penguji, tanggal. Margin dan spasi juga bisa diubah di sini |
| `chapters/` | Bab |
| `frontmatter/` | Abstrak, kata pengantar, pernyataan |
| `references.bib` | Daftar pustaka |
| `figures/` | Gambar |
| `main.tex` | Urutan bagian. Ubah hanya untuk menambah atau menghapus bab |

## Cadangan

Tesis tersimpan di `projects/` dan tidak ikut terunggah ke repo ini. Versi tersimpan berada di disk yang sama, jadi **itu bukan
cadangan**. Simpan salinan lain, misalnya di repo GitHub **privat** milik Anda. Caranya ada di [README.md](README.md).

## Lisensi

MIT. Tidak berafiliasi dengan Overleaf maupun kampus mana pun. Lisensi, privasi, dan etika: [docs/LEGAL.md](docs/LEGAL.md).
