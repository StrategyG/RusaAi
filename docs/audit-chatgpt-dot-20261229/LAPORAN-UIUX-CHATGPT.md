# Laporan UI/UX ChatGPT Plus — Observasi Tampilan Saja

Tanggal: 29 Desember 2026, ±16.30 WIB
Profil teramati: JJG / Plus, desktop ±1920px, tema terang
Metode: audit baca-saja di browser cloud. **Chat tidak digunakan sama sekali** — tidak ada prompt dikirim, tidak ada chat lama dibuka/dibaca, tidak ada pengaturan/model/tema diubah, tidak ada hapus/arsip/upgrade/pembelian/logout. Menu/dialog dibuka lalu ditutup tanpa memilih opsi yang mengubah keadaan. Judul/isi chat tidak dicatat.

## 1. Layar utama (New chat)
- Tiga zona: sidebar kiri, area utama tengah yang luas dan dominan kosong, composer melayang di tengah-bawah area utama.
- Top bar hampir tidak ada; hanya ikon kecil "Temporary chat" di kanan atas.
- Empty state sangat bersih: satu heading besar "What's on the agenda today?", di bawahnya composer, sisanya ruang putih kosong. Tanpa chip saran, kartu, atau banner.
- Placeholder composer "Ask ChatGPT", langsung fokus saat halaman dibuka.
- Hierarki: heading terbesar, composer elemen interaktif utama, sidebar kecil dan tenang.

## 2. Sidebar (struktur saja)
Dari atas ke bawah:
- Logo "ChatGPT", ikon Search, ikon "Hide sidebar".
- Navigasi: "New chat" (aktif, latar abu membulat), "Dot" (badge unread biru "1"), "Space", "Plugins", "More".
- "Projects": heading kecil abu, tombol opsi + tambah, keadaan kosong "No projects".
- "Recents": heading kecil abu, opsi + "New chat outside a project", daftar riwayat; kontrol "Pin chat"/"Chat actions" muncul saat baris disorot.
- Bawah: avatar "JJG", nama "JJG", label kecil "Plus", tombol Usage berbentuk cincin (saat diamati: sisa 5 jam 92%, mingguan 96%).

## 3. Pemilih model
- Label model terlihat "6.2 Sol" dengan penanda buka pemilih; di composer ada label kecil "Instant" yang tampak abu/disabled pada keadaan kosong.
- Popover pemilih berisi slider "Power" nilai "1 of 5" dan teks "6.2 Sol Instant". Slider tidak digerakkan; nama level 2–5 NOT VERIFIED.

## 4. Composer
- Kapsul/pill membulat penuh, putih, border abu sangat tipis, bayangan sangat lembut, lebar ±40% layar, terpusat.
- Kiri ke kanan: tombol "+" ("Add files and more"), textbox "Ask ChatGPT", label "Instant", mikrofon "Dictate", tombol voice lingkaran biru muda "Start Voice" (tampak disabled saat kosong).
- Menu "+": "Add photos & files", "Create image", "Web search", "Deep research", "Apps", "More tools" (sebagian abu/disabled). Submenu "Apps"/"More tools" NOT VERIFIED.
- Tombol kirim tidak terlihat saat kosong; perilaku saat terisi teks NOT VERIFIED (audit melarang mengetik/mengirim).

## 5. Menu profil & Settings
- Menu profil: header "JJG / Plus", item "Settings", "Help", "Log out".
- Settings: panel kiri tab, panel kanan konten. Tab terlihat: Account, General, Notifications, Personalization, Speech, Data controls, Builder profile, Connected apps, MCP servers, Security, Subscription, Browser controls, Archived chats. Di bawah viewport NOT VERIFIED.
- Tab Account memuat antara lain Email, Phone number, Full name, Language, Data sharing, Developer mode, Two-step verification, Log out, Delete account. Nilai tidak dicatat, tidak ada yang diubah.

## 6. Navigasi lain
- "More": Library, Images, Scheduled, Sites, Usage, New window. Usage = popover batang progres "5-hour usage" dan "Weekly usage".
- "Space": heading "Welcome to Space"/"ChatGPT Space", tab "Suggested"/"Yours", grid kartu dengan tombol "Use", CTA "Create in Space". Dialog sambutan langkah "1 of 3" ditutup tanpa Continue; langkah 2–3 NOT VERIFIED.
- "Plugins": judul "Plugins", subjudul "Discover plugins to extend ChatGPT", pencarian "Search plugins", daftar dua kolom kartu plugin (ikon, nama, deskripsi, tombol "+"). Tidak ada kartu diklik.

## 7. Bahasa visual
- Tema terang: area utama putih, sidebar abu sangat muda, teks hitam/abu gelap, sekunder abu.
- Aksen biru muda hemat: badge unread, avatar, tombol voice, cincin Usage.
- Sans-serif; heading besar medium, label sidebar kecil-sedang, label paket/heading bagian kecil abu.
- Radius: item sidebar membulat lembut, composer pill penuh, kartu membulat sedang, popover membulat + bayangan lembut.
- Border abu sangat tipis; bayangan nyaris hanya composer dan popover.
- Area utama lapang; sidebar rapat fungsional tapi berjarak nyaman. Ikon garis tipis monokrom kecil, konsisten.
- Perkiraan: sidebar ±17% lebar layar (±320px/1920px), composer ±40% terpusat.

## 8. Pola UX
Teramati:
- Progressive disclosure kuat: kemampuan kompleks di balik "+", "More", submenu; layar awal hanya satu pertanyaan + satu kotak input.
- Status jujur terlihat: badge unread, cincin Usage kuota, label paket profil.
- Satu gaya popover menu dan item sidebar; tombol primer jarang dan tidak berteriak.
- Shortcut hanya pada label aksesibel (Alt+Arrow pindah bagian sidebar, Alt+T Notifications); tooltip visual tidak muncul selama audit.

Inferensi:
- "Satu pintu masuk" membuat produk terasa aplikasi chat, bukan dashboard.
- Ruang kosong besar membantu fokus, tapi pengguna baru bisa merasa kosong tanpa petunjuk kemampuan.
- Search global selalu terlihat memudahkan; banyak pintu kemampuan mirip (Space/Plugins/Apps/Library) hierarkinya kurang jelas dari label saja.

## 9. Sintesis untuk RusaAi (rekomendasi, bukan klaim tampilan ChatGPT)
| Pola teramati | Keputusan | Alasan |
|---|---|---|
| Empty state satu heading + composer pill terfokus | Adopsi | Paling chat-first dan simpel, rasa Dot/WhatsApp |
| Sidebar tenang: logo, New chat, daftar, profil bawah | Adopsi | Navigasi jelas tanpa mengorbankan area chat |
| "+", "More", menu profil sebagai progressive disclosure | Adopsi | Kemampuan berat tidak mengotori layar; sejalan gerbang persetujuan |
| Indikator Usage kuota per jendela waktu | Adaptasi | RusaAi tampilkan status Lokal vs Mode Flow dengan kata-kata, bukan hanya cincin |
| Slider "Power" 1–5 | Adaptasi | Kurang transparan; RusaAi pakai label jelas "Mode Lokal" vs "Mode Flow" + penjelasan satu baris |
| Badge unread angka | Adopsi | Status terlihat tanpa membuka halaman |
| Dot/Space/Plugins katalog terpisah | Adaptasi hati-hati | RusaAi cukup satu pintu "Alat" dengan izin eksplisit per alat |
| Menu "+" lampiran/gambar/web/riset/apps | Adaptasi | Grouping dipertahankan, alat keluar perangkat wajib gerbang persetujuan terlihat |
| Settings bertab banyak | Adaptasi | RusaAi tab sedikit: Umum, Data & Privasi, Koneksi Mode Flow, Izin/Alat, Akun |
| Warna netral terang, aksen hemat, ikon garis tipis | Adopsi | Bersih, profesional, tidak melelahkan mata |
| Nama model teknis ("6.2 Sol", "Instant") | Hindari | Terlalu teknis; pakai istilah pengguna |
| Slider tanpa label level terbaca | Hindari | Melanggar status jujur |
| Banyak pintu kemampuan sejenis | Hindari | Melanggar prinsip simpel |

## NOT VERIFIED
Streaming jawaban, aksi pesan, tampilan percakapan berisi, lebar kolom chat aktif, tampilan mobile/responsif, nama level Power 2–5, isi submenu "More tools"/"Apps", langkah 2–3 dialog Space, tab Settings di bawah viewport, tombol kirim saat composer terisi, tooltip visual.

## Kesimpulan
Kerangka luar ChatGPT kuat sebagai acuan RusaAi: chat-first, sidebar tenang, composer pill, progressive disclosure, status ringkas. Pemilih model, katalog kemampuan, dan label teknisnya diadaptasi/dihindari demi Mode Lokal vs Mode Flow yang jelas, status jujur, dan gerbang persetujuan eksplisit.

---

# Ronde Detail 2 — 29 Desember 2026 ±16.34–16.37 WIB

Tetap baca-saja dan tanpa menggunakan chat: tidak mengetik di composer, tidak membuka chat/judul chat, slider Power tidak digeser, nilai Settings tidak diubah, nilai pribadi tidak dicatat. Ukuran dari screenshot 1920×959px; PERKIRAAN = estimasi visual, TERUKUR = terbaca dari field/struktur.

## Token visual
- Tema Light; Background **#FCFCFC**, Foreground **#0D0D0D** (TERUKUR di Settings > Appearance).
- Sidebar ±340px (±18%); ter-collapse rel ikon ±52px.
- Baris item sidebar tinggi ±36px, radius ±8px, ikon ±18–20px.
- Logo ±17–18px bold; heading Projects/Recents ±13px abu; profil ±14px, paket ±12px abu.
- Heading sambutan ±28–32px medium, berganti antar pemuatan ("What's on the agenda today?" / "What's on your mind today?").
- Composer lebar ±770px (±40%), tinggi ±54px, radius pill ±27px, jarak dari heading ±28px; placeholder ±16px abu.
- Chip saran muncul setelah beberapa saat di bawah composer, bisa ditutup "Dismiss".
- Sidebar ±#F9F9F9 vs area utama mendekati #FCFCFC; aksen avatar ±#2E7FC2, voice ±#AECBFA (PERKIRAAN hex).
- Popover radius ±12px; kartu ±12–16px; padding sidebar ±16px; jarak grup ±24–32px.

## Interaksi permukaan
- Hover Space: tombol "+" kecil "Create in Space" muncul di kanan baris; tanpa tooltip teks.
- Hover ikon kanan atas: tooltip hitam kecil "Temporary chat" ±12px radius ±6px. Ikon tidak diklik.
- Hover Search: tooltip "Search" + chip "Ctrl K".
- Item aktif latar abu membulat penuh; hover latar abu tipis; composer langsung fokus; Start Voice dan label Instant tampak disabled saat kosong; Pin chat/Chat actions hanya saat hover baris riwayat.

## Search
Dialog selebar area utama, latar redup, kotak besar placeholder "Search chats", tombol Close, tab "All"/"Projects", chip "Ctrl K". Keadaan kosong tanpa daftar hasil. Ditutup Esc tanpa mengetik/memilih.

## Collapse/expand sidebar
Hide sidebar → rel ikon ±52px: Search, Show sidebar, New chat, Dot, Space, Plugins, More, avatar + Usage di bawah, label hilang. Show sidebar mengembalikan ±340px.

## Menu "+" composer (keadaan ronde 2)
Daftar alat scroll langsung: Add photos & files ("Upload from this device or Google Drive"), Add Space files (disabled), Create image, Web search (disabled), Work in a project (disabled), Deep research, Sketch (disabled), Template Creator, Presentations (disabled), PDF, Documents, Spreadsheets, skill-creator; kaki menu kotak "Type to search plugins". Ekor daftar NOT VERIFIED. Catatan: bentuk menu berbeda dari ronde 1 (Apps/More tools) — menu berubah antar-sesi.

## More dan halamannya
Menu More ronde 2: Images, Sites, Scheduled, Maps, Deep research, Codex, Customize sidebar (ronde 1: Library, Images, Scheduled, Sites, Usage, New window — berubah antar-sesi).
- Images: heading "What will you create?", prompt "Describe your image...", chip gaya Photo/Stickers/3D/Illustration/Logo/Poster/Product mockup, label "Your images"/"Newest", grid kosong.
- Sites: dialog "Sites terms" ditutup tanpa Continue; latar katalog kartu template.
- Scheduled: heading + "Tasks run automatically on a schedule.", tombol hitam "New task", tab Active/Paused, "Search tasks", empty state "No scheduled tasks yet".
- Library NOT VERIFIED (tidak ada di menu ronde 2); Maps/Deep research/Codex/Customize sidebar label saja.

## Dot, Space, Plugins
- Dot tidak dibuka (batasan chat): hanya label, ikon, badge unread. Isi NOT VERIFIED.
- Space: tab Suggested/All/Spaces; baris Pages/Slides/Sheets/Images/Sites/Meetings; cari, tombol hitam "+ Create", Notifications, Open filters, toggle Grid/List view (List pressed); daftar baris thumbnail+nama+tanggal+ikon jenis+aksi; baris Template (Site/Presentation/Sheet/Doc/Meeting notes/Image).
- Plugins: judul + "Discover plugins to extend ChatGPT" + "Search plugins"; tanpa filter kategori; dua kolom kartu ikon ±34px, nama, deskripsi, tombol "+" bulat aktif visual.

## Settings per tab (label + kontrol saja)
Navigasi berkelompok dengan "Search settings": Profile; Account (Security and login, Account, Parental controls, Safety & wellbeing, Usage, Billing); App (General, Appearance, Notifications, Voice, Personalization, Pets, Keyboard); Data & Privacy (Archived chats, ChatGPT storage, Data controls); Integrations (Plugins, Passwords, Browser, Cloud computer); Coding (Connections, Codex Cloud, Code Review).
- Account: Email, Log out, Delete account, Phone number, Full name, Language/Data sharing/Developer mode/Allowed email domains (dropdown), Two-step verification.
- General: Theme, Language, Turn on notifications, Show experimental features, Sounds, Follow-up behavior, Auto-switch to ChatGPT, ChatGPT home, Show chat previews/archived tasks/memory sources in sidebar.
- Notifications: sub-tab Chats/Tasks; toggle Notifications, Browser/Chat notifications, Follow-up suggestions, Notification preview; dropdown Notify me, Notification sound; Tasks baris dengan kontrol Test.
- Personalization: Custom instructions, Memory, Memory sources, Reference saved memories/chat history (toggle), Personality, Profile picture.
- Voice: pilihan suara, Language, Sensitive content, Always speak replies, Start voice chat.
- Data controls: Improve the model for everyone, Chat history & training, Export data, Share links, Share to iMessage, Chat sharing, Third-party links, Delete all chats, Download your data, Developer mode, Open app in browser.
- Security and login: Passkey/Add passkey, Two-step verification, Log out all sessions, Active sessions.
- Billing: Manage plan, Cancel plan, Manage subscription, View invoice history, Payment method, Add promo code.
- Browser: Search websites, Allowed/Blocked websites, Allow all websites.
- Plugins: Installed plugins, baris ikon+nama+toggle/pengaturan.
- Archived chats: Search archived chats, Manage, baris dengan Unarchive/Delete (judul tidak dicatat).
- Appearance: Theme Light, Accent color swatch, Background #FCFCFC, Foreground #0D0D0D, Font size Small/Default/Large.
- Keyboard: daftar shortcut (New chat, New temporary chat, Focus chat input, Show keyboard shortcuts, Settings, Search, Open/Close sidebar, Archive/Pin/Rename/Share/Delete chat, Show sidebar sections menu).
- Belum dibuka isinya: Parental controls, Safety & wellbeing, Usage (tab), Pets, ChatGPT storage, Passwords, Cloud computer, Connections, Codex Cloud, Code Review.

## Masih NOT VERIFIED
Dot isi layar; Library; Maps/Deep research/Codex/Customize sidebar halaman; ekor menu "+"; tab Settings yang belum dibuka di atas; Temporary chat sesudah aktif; level Power 2–5; hasil Search; responsif/mobile (viewport tidak bisa diubah terkendali); streaming, aksi pesan, isi percakapan (terhalang batasan jangan menggunakan chat).

Semua permukaan ditinggalkan seperti semula: New chat, sidebar expand, tanpa perubahan pengaturan/model/tema/plugin/data.

---

# Ronde Penutup — 29 Desember 2026 ±16.38–16.41 WIB

Tetap baca-saja tanpa menggunakan chat. Catatan jujur: membuka Deep research memasang chip alat di composer kosong (tanpa prompt terkirim), dibersihkan dengan kembali ke New chat; verifikasi akhir composer kosong.

## Celah yang ditutup
- **Settings semua tab kini dibuka:** Parental controls (Link teen/parent account, toggle Additional controls), Safety & wellbeing (Crisis resources, Trusted contact), Trusted contact, Usage (Overview/Breakdown, periode 7/30/90 hari, kartu Messages/Credits used/Images created/Voice minutes/Deep research runs/Codex runs), Pets, ChatGPT storage, Passwords, Cloud computer, Connections, Codex Cloud, Code Review. Label + pola kontrol saja, nilai pribadi tidak dicatat, tidak ada yang diubah.
- **More:** Maps (composer "Ask ChatGPT what's nearby", kartu Share your location, peta buram; tombol tidak diklik), Deep research (heading "Where should we begin?", chip alat, toggle Chat/Work), Codex (dialog ilustrasi + tautan keluar, ditutup Esc), Customize sidebar (daftar item pegangan seret + toggle tampil/sembunyi, Done).
- **Menu "+":** daftar berakhir di "skill-creator" (enumerasi DOM lengkap), kaki "Type to search plugins"; disabled terkonfirmasi: Add Space files, Web search, Work in a project, Sketch, Presentations.
- **Keyboard shortcut persis:** New chat Ctrl+Shift+O; Search chats Ctrl+K; Focus chat input Shift+Esc; New temporary chat Ctrl+Shift+N; Open/Close sidebar Ctrl+B; Toggle sidebar sections Ctrl+Shift+S; Open profile menu Ctrl+Shift+P; Go to previous/next chat Ctrl+Shift+[ / ]; Previous/Next response Ctrl+Shift+ArrowUp/Down; Stop generating Esc; Show keyboard shortcuts Ctrl+?; Show sidebar sections menu Ctrl+Alt+S; Toggle chat preview sidebar Ctrl+Alt+P; Settings Ctrl+,; Composer Alt+L. Archive/Pin/Rename/Share/Delete chat tidak ada di daftar Keyboard.
- **Appearance:** Accent color Default/Blue/Purple/Pink/Red/Orange/Yellow/Green/Teal; Background #FCFCFC; Foreground #0D0D0D; Font size Small/Default/Large; Theme aktif Light (daftar dropdown tidak dibuka).
- **Space:** tab All dan Spaces terpetakan strukturnya. **Plugins:** berkelompok kategori (Popular, New & Noteworthy, Small Business, Real Estate, Productivity, Communication, Creativity, Developer Tools, Healthcare, Finance, Travel, Entertainment, Education, Sales, Marketing, Legal, Accounting, Business & Operations, Data & Analytics, Scientific Research, Security, Other), tab Plugins/Skills, Manage, Filter by ownership, tombol Add; kartu Connect/Open (desktop only)/Unavailable.
- **Opsi Projects:** Sort chats by (submenu), New project, New window. **Opsi Recents:** Sort chats by, Archive all chats (tidak diklik), New window.
- **Usage kini:** 5-hour 87% left, Weekly 95% left, Credits 0, Manage usage.

## Skor kelengkapan final (penyebut 24 permukaan)
- 17 detail PASS, 1 sebagian (pemilih model: level Power 2–5 tidak digeser), 6 NOT VERIFIED (Dot, percakapan/streaming/aksi pesan, mobile/responsif, Temporary chat aktif, hasil Search, composer terisi).
- Seluruh UI/UX: (17 + 0,5) / 24 = **±73%**.
- Cakupan yang boleh diamati tanpa chat/baca-saja/desktop (penyebut 18): (17 + 0,5) / 18 = **±97%**.
- **Belum 100%** pada penyebut mana pun. Sisa kecil yang masih bisa diamati: daftar dropdown Theme, isi flyout Sort chats by, tab Skills + dropdown Add di Plugins. Sisa besar terhalang batasan jangan menggunakan chat dan viewport mobile yang tidak bisa diubah terkendali.

---

# Chat ke Dot tentang Sistemnya — 29 Desember 2026 ±16.44–16.45 WIB

Atas perintah user, satu pesan dikirim ke Dot menanyakan sistemnya yang berjalan (arsitektur, ingatan, alat/aplikasi, latar belakang, persetujuan/privasi, suara/antarmuka, batasan), dengan larangan menjalankan alat/menghubungkan aplikasi/membuat jadwal. Pesan terkirim 16.44, status "dot is typing…", balasan utuh 16.45, tanpa dialog izin. Isi berikut adalah klaim Dot sendiri, belum verifikasi independen.

## Jawaban Dot (ringkasan setia)
1. **Arsitektur:** asisten AI pribadi OpenAI di ekosistem ChatGPT: model AI + komputer cloud + aplikasi/alat + antarmuka chat. Alur: pesan → model → alat/komputer bila perlu → hasil → chat. Di sesi ini: komunikasi via ChatGPT aktif; komputer cloud pernah dipakai tetapi **tidak ada komputer aktif terhubung saat ini**; bukan program yang terus berjalan di perangkat user; nama model per respons tidak diketahui pasti.
2. **Ingatan:** memakai konteks percakapan sebelumnya dan riwayat ChatGPT, diperbarui seiring percakapan, tidak sempurna dan bukan rekaman lengkap. Koreksi user dipakai sebagai acuan terbaru; Memory dikelola lewat Settings.
3. **Alat/aplikasi (tabel klaim Dot):** Chat aktif; pencarian web, riwayat, Library pernah berhasil; komputer/browser cloud pernah dipakai, kini tidak terhubung; olah dokumen/Excel/gambar tersedia sesuai alat; pengingat/terjadwal tersedia tetapi tidak diaktifkan; Notion meminta login; email/kalender/Slack/Teams belum terkonfirmasi aksesnya; komputer fisik user tidak ada akses aktif. Kemampuan aplikasi ≠ akses akun; perlu koneksi/login/persetujuan tersendiri.
4. **Latar belakang:** tugas jadwal/pemicu dapat berjalan saat chat tidak dibuka lalu melapor ke chat; bukan mengawasi seluruh aktivitas real-time; bergantung kemampuan, pemicu, dan akses yang diizinkan.
5. **Persetujuan/privasi:** wajib izin untuk kirim email/pesan ke orang lain, pembelian/pembayaran, berbagi dokumen pribadi, ubah pengaturan penting/tindakan sulit dibatalkan. Tugas biasa dapat tanpa izin berulang. Data diproses layanan OpenAI; Dot eksplisit tidak menjanjikan kerahasiaan mutlak; jangan kirim kata sandi/PIN/OTP lewat chat.
6. **Suara/antarmuka:** teks dan, bila didukung, file/gambar/kartu interaktif. Sesi ini chat teks; tidak mendengar mikrofon, melihat layar, atau panggilan suara; ketersediaan suara di akun ini belum diverifikasi Dot.
7. **Batasan:** bukan manusia, bisa salah paham/ingat/jawab, akses tidak tanpa batas, tidak menjamin semua tugas berhasil, tidak boleh mengaku selesai bila belum terverifikasi, batas berbeda menurut akun/perangkat/sesi.

## UI layar Dot
Gelembung chat bergantian dengan cap waktu; tombol profil avatar titik "Dot" di tengah atas; kanan atas "Dot controls": More, Start call, Summary; composer pill "+", "Send a message", Dictate, Send. Sesudah jawaban: artikel heading 1–7 + tabel kemampuan (Copy table), aksi React/Reply, composer kosong fokus.

## QC
Terverifikasi langsung hanya pengiriman satu pesan, status mengetik, balasan utuh, tanpa dialog izin, dan UI sesudahnya. Klaim sistem Dot adalah pernyataan Dot sendiri, bukan bukti independen, sampai diuji lewat jalur lain.

---

# Penutupan Celah QC — 29 Desember 2026 ±16.47–16.50 WIB

Atas pilihan user, celah QC tersisa diuji di cloud browser (browser perangkat tidak dipakai). Hanya dua pesan tes "balas OK" dikirim; tanpa pembelian, koneksi aplikasi, izin alat/mikrofon/kamera, hapus/arsip chat lama, atau perubahan permanen pengaturan/tema/urutan.

1. **Dot controls — PASS sebagian.** More: "Dot's computer", "Pause", "Advanced" (submenu "Reboot", "Delete" merah), tidak ada yang dipilih. Summary: panel kanan avatar Dot, tab Activity/Files/Customize, "Edit appearance", "Activity options"; Activity kosong "No activity yet"; isi pribadi tidak dikutip; panel ditutup. Start call: klik langsung memicu permintaan mikrofon tanpa dialog persiapan; browser menolak ("Microphone access was denied"), kartu ditutup, tidak ada panggilan berlangsung. Isi menu Dot's computer, Activity options, tab Files/Customize tidak dibuka demi menghindari data pribadi/keadaan komputer Dot.
2. **Chat utama — PASS.** Composer terisi: tombol Start Voice berganti Send biru aktif, tinggi tetap satu baris. Pesan tes terkirim, judul "Tes UI OK", streaming menampilkan "ChatGPT is responding" + tombol Stop kotak + status sidebar "Working", jawaban persis "OK". Aksi asisten: Copy, Good/Bad response, Read aloud, More actions (Edit in sidebar, Copy, Read aloud, Select text, Share, Regenerate response, Report merah) — hanya dibuka lalu Esc. Aksi user: Copy, Edit. Chat tes tidak dihapus, ada di Recents.
3. **Temporary chat — PASS.** Heading "This is a temporary chat", subteks tidak disimpan di riwayat/memori dan dihapus dari sistem dalam 30 hari, pill Personalized, tombol Turn off temporary chat, textbox "Ask ChatGPT, Temporary chat", Send disabled menggantikan Start Voice. Pesan tes dijawab "OK", gelembung user berbingkai putus-putus, tombol Save chat tidak diklik. Chat sementara tidak muncul di Recents; New chat mengembalikan mode normal terverifikasi.
4. **Hasil Search — PASS.** Kata "tes": dialog Global search bertab All/Chats/Images/Documents/Pages/Projects, tombol Clear, tepat 1 baris hasil terpilih dengan highlight kata kunci dan tanggal "Today" (judul pribadi tidak dikutip), petunjuk ↑↓/↵/esc di kaki dialog. Ditutup Escape tanpa membuka hasil.
5. **Slider Power — PASS, dikembalikan level 1.** 1: 6.2 Sol Instant (Everyday tasks); 2: 6.2 Sol Medium (Deeper reasoning); 3: 6.2 Sol High (Complex problems); 4: 6.3 Astra Light (Increased usage, keluarga model berganti Sol→Astra); 5: 6.3 Astra Medium (Increased usage). Digeser kembali ArrowLeft 4×, terverifikasi "1 of 5" / 6.2 Sol Instant.
6. **Theme — PASS sebagian.** Radiogroup System/Light/Dark (awal System, tidak diubah). Dropdown preset "Light code theme ChatGPT": kelompok ChatGPT themes (ChatGPT tercentang), Codex themes (submenu), Syntax themes (submenu); enumerasi penuh submenu Codex/Syntax tidak tuntas. Ditutup Esc, tema tidak berubah.
7. **Sort chats by — PASS.** Opsi Recents: Organize sidebar, Sort by, Filter by, Show sections. Flyout Sort by: "Last updated" tercentang aktif, "Manual order". Tidak diklik, urutan tidak berubah.
8. **Plugins Skills + Add — PASS.** Tab Skills: Search skills, Add skill, Installed berisi skill-creator, Created by me. Dropdown Add skill: Create new skill, Upload skill, Add from GitHub, Browse plugins. Dropdown Add Plugins: Create plugin, Upload plugin archive, Add custom MCP server. Semua ditutup tanpa memilih.
9. **Mobile/responsif — NOT VERIFIED.** Alat browser sesi ini tidak punya pengubah lebar viewport terkendali; layout ±390px tidak diklaim. Browser perangkat tidak dipakai sesuai batasan.

Keadaan akhir: sidebar expand, profil JJG/Plus, Usage 5-hour 87% left / Weekly 95% left, Power level 1, tema tidak berubah, mode normal. Skor audit: **23/24 permukaan detail PASS ≈ 96%**; tersisa mobile/responsif NOT VERIFIED dan sub-item kecil (enumerasi submenu Codex/Syntax themes, isi menu Dot's computer/Activity options, tab Files/Customize Dot).

---

# Submenu Kecil Tersisa — 29 Desember 2026 ±16.51–16.53 WIB

Enumerasi baca-saja; tidak ada item dipilih/diubah, komputer Dot tidak dibangunkan, tidak ada pesan dikirim.

1. **Codex themes — PASS.** Dropdown preset hanya dua kelompok: ChatGPT themes (ChatGPT tercentang) dan Codex themes. Flyout Codex berisi tepat 18 tema tanpa centang aktif: Codex Dark, Codex Light, Ayu Mirage, Catppuccin, Dracula, Everforest, GitHub, Gruvbox, Kanagawa, Material, Monokai, Night Owl, Nord, One Dark, Rose Pine, Solarized, Tokyo Night, Vitesse. Ditutup Esc.
2. **Syntax themes — NOT VERIFIED / tidak ada di UI saat ini.** Label itu tidak tampil di dropdown preset maupun bagian Advanced Appearance (hanya Accent color, Background, Foreground, Font size, ChatGPT storage > Manage). Koreksi atas catatan ronde sebelumnya yang menyebut kelompok Syntax themes. Tema terverifikasi tidak berubah: System, preset ChatGPT, Background #FCFCFC, Foreground #0D0D0D.
3. **Dot's computer — PASS.** Panel kanan "Your dot's computer": status "Connecting to browser…" lalu kartu "Couldn't connect" / "Browser is sleeping" / "Click to wake", tombol Enter full view dan Close. Kartu tidak diklik; komputer Dot dibiarkan tidur. Ini menguatkan pengakuan Dot bahwa komputer cloud tidak sedang terhubung.
4. **Activity options — PASS.** Hanya kelompok Sort by: Status (tercentang) dan Last updated. Tidak dipilih.
5. **Tab Files Dot — PASS.** Keadaan kosong "No files yet" / "Files your dot creates will appear here." Jumlah file 0, tanpa tombol unggah/unduh/hapus.
6. **Tab Customize Dot — PASS (label kontrol).** Baris: Name, Avatar, Color, Emoji, Personality, Custom instructions, Proactive, Heartbeat, Noise, tombol Show 5 more; sesudah diperluas: Computer, Sandbox, Plugins, Browser history, Memory. Isi di balik baris tidak dibuka (risiko ubah nilai/teks pribadi); tidak ada nilai diubah.

Keadaan akhir: layar Dot, panel tertutup, sidebar expand, JJG/Plus, Usage 87%/95%, composer kosong, komputer Dot tetap tidur, tema tidak berubah. Skor audit tetap **23/24 permukaan ≈ 96%**; satu-satunya permukaan tersisa mobile/responsif NOT VERIFIED.
