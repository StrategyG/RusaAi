def prompt_card(group, question):
 # Chosen only by task family, never by row, key, order, or answer.
 examples={
 'perintah':('Anda adalah pemilih menu. Balas HANYA salah satu nama menu. Jangan mengerjakan perintah.',[
 ('Siapa yang bisa mengelola toko?','akun'),('Syarat registrasi layanan?','platform'),('Carikan kutipan berkas PDF.','pustaka'),('Harga sesudah diskon?','presisi'),('Berapa 8 ditambah 3?','hitung')]),
 'ekstraksi':('Salin persis isi kolom yang diminta. Jawab nilainya saja. Jangan tulis judul kolom.',[
 ('Salin hanya nilai kolom cabang.\ncabang: Palu; mitra: Deni','Palu'),('jumlah: 56; pemesan: Lulu\nApa isi jumlah? Balas nilainya saja.','56')]),
 'draf':('Buat tepat satu pesan sopan berbahasa Indonesia. Ikuti pola contoh, salin topik, nama produk dan hari dari permintaan. Jangan menjawab isinya.',[
 ('Tulis permintaan konfirmasi jumlah jeruk untuk besok.','Mohon konfirmasi jumlah jeruk untuk besok.'),('Pesan singkat: minta konfirmasi harga pena untuk hari ini.','Mohon konfirmasi harga pena untuk hari ini.')]),
 'kelengkapan':('Bandingkan nama kolom wajib dengan data. Jika ada kolom wajib yang tidak tercantum, jawab KURANG. Jika semuanya ada jawab LENGKAP. Hanya satu kata.',[
 ('Wajib: cabang, kode. Data: cabang: Ambon; warna: biru','KURANG'),('Wajib: jenis, ukuran. Data: ukuran: L; jenis: baju; lokasi: Bali','LENGKAP')])}
 system, demos=examples[group]
 def fmt(role,text):return '<|im_start|>'+role+'\n'+text+'<|im_end|>\n'
 return fmt('system',system)+''.join(fmt('user',q)+fmt('assistant',a) for q,a in demos)+fmt('user',question)+'<|im_start|>assistant\n'

