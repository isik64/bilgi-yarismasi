# Bilgi Yarışması — Proje Durumu

_Son güncelleme: 29 Kasım 2026 (gece)_

> **Yeni oturuma not:** Bu dosyayı baştan sona oku. Kod değişiklikleri doğrudan `index.html` üzerinde yapılır ve `main` dalına gönderilir (GitHub Pages oradan yayınlar). Bir işe başlamadan önce kullanıcıdan onay al; "PLAN" bölümündeki sırayı izle.

## Bağlantılar

| | |
|---|---|
| Site | https://isik64.github.io/bilgi-yarismasi/ |
| GitHub deposu | `isik64/bilgi-yarismasi` (main dalı, GitHub Pages ile yayında) |
| Firebase Realtime DB | https://bilgi-yarismasi64-default-rtdb.europe-west1.firebasedatabase.app |
| Yükleme sayfası (elle) | https://github.com/isik64/bilgi-yarismasi/upload/main |

- Claude GitHub uygulaması depoya kurulu. Claude değişiklikleri doğrudan `main` dalına gönderebilir (oturuma "push" izni verilmesi gerekir).
- Firebase kuralları yalnızca `rooms/$room` yoluna okuma/yazma izni veriyor.
- Hatalı soru bildirimleri Firebase'de `rooms/_rapor` altında toplanıyor.
- Firebase ücretsiz plan: aynı anda en fazla 100 bağlantı (tüm odaların toplamı).

## Depodaki dosyalar

| Dosya | Ne işe yarar |
|---|---|
| `index.html` | Oyunun tamamı tek dosyada; 7.934 soru içine gömülü (~1,5 MB) |
| `DURUM.md` | Bu dosya |
| `tools/soru_araci.py` | Soru bankasını Claude Batch API ile kontrol eden / yeni soru üreten araç (aşağıya bak) |
| `logo.png` | Ana ekranın üstündeki kupa logosu (şeffaf arka plan, 720 px) |
| `manifest.json` | Telefona uygulama olarak yükleme ayarları |
| `sw.js` | Service worker: ağ öncelikli; internet yoksa son sürüm açılır |
| `icon-192.png`, `icon-512.png`, `apple-touch-icon.png` | Uygulama ikonları |

## Oyun modları

- **Tekli:** kişisel rekor tutulur.
- **⚔️ Karşı Karşıya** (eski adı Eşli): tek telefonda iki kişilik düello (üst yarı ters döner).
- **Çok oyunculu oda:** 4 haneli oda kodu, herkes kendi telefonundan oynar. Rahat oynanan sayı yaklaşık 20-30 kişi (en fazla 3 kişiyle test edildi).
- **📅 Günün Yarışması:** o gün herkese aynı 10 soru; sonuç 🟩🟥 karelerle paylaşılır.

## Özellikler

- Son soru çift puan (5+ soruluk oyunlarda).
- Jokerler: her oyunda bir kez ✂️ 50:50, ⚡ 2x puan ve 🎯 Bahis (puanın %25'i, `BET`; bilirse kazanır, bilemezse kaybeder).
- 💎 Az bilinen bonusu: odada 3+ kişi varken `300*(1-bilen/oyuncu)` ek puan (x2 ve final çarpanından önce eklenir).
- ⚡ Hızlı tur: süre olarak "⚡ 10 sn" seçilince soru sayısı 20'ye çıkar, yalnızca kısa sorular gelir (`okT`: soru ≤60, şıklar ≤22 karakter, K hariç).
- 🧒 Çocuk (`KID`): `z===1&&c===1` sorular; Emoji, İlginç bilgiler, Meslek, Bayraklar 3 kat ağırlıklı (`KIDW`). Memleket, Tarih, Osmanlı, Din, Edebiyat, Sözel mantık, Mantık, İlkler, Gündem, Yeşilçam yok.
- Oyun sırasında ✕ ile ayrılma (tekli, oda, eşli). Oda sahibi ayrılırsa oda kapanır (onayda uyarılır).
- Odaya en fazla 30 kişi (`MAXP`).
- 🤝 Takım modu (oda ayarı "Oyun türü", `set.tm`): takımlar `S.tmA` (id→"r"/"b"), oyuncu isteği `players/{id}/tm` (ilk harf takım + rastgele ek). Yeni gelen küçük takıma girer; oda sahibinde "🎲 Takımları karıştır". Takım puanı = üyelerin ortalaması. Takımdaki herkes (en az 2 kişi) doğru bilirse herkese +200 (`TEAMB`).
- 🥊 Rekabet modu (oda ayarı "Konu seçimi", `set.rk`): her sorudan önce `startVote` 5 rastgele konu sunar (8 sn, `VOTE_MS`); oy `players/{id}/vote`. Oyunda bir kez 🃏 Konu jokeri (`vote.j`, kullananlar `S.vju`): joker varsa yalnızca joker konuları eşit şansla kuraya girer. `endVote` kazananı seçer (beraberlik/oy yoksa rastgele), soruyu o konudan çeker; `vpick` aşamasında dolma + kaybolma + beraberlikte "ring" animasyonu (`drawVPick`), sonra soru.
- Açılış: Firebase bağlanınca ana ekran yeniden çizilmez (`homeConn`); logo 540 px / 117 KB, boyutu tanımlı.
- 🏆 Haftalık lig: Günün Yarışması'nın ilk sonucu `rooms/_lig_{2026W49}/{cihazId}/d/{tarih}` yoluna yazılır (cihaz kimliği localStorage `by_id`). Ana ekranda ve günlük bitiş ekranında "🏆 Haftalık lig": bu haftanın ilk 30'u ve geçen haftanın şampiyonu 👑. Hafta ISO (Pazartesi başlar).
  - **Güvenlik:** kurallar gereği herkes bu yola yazıp silebilir (sahte puan, tabloyu silme). Arkadaş grubu için sorun değil; büyürse Firebase'de `_lig_` için ayrı kural yazılmalı.
- Seri bonusu (üst üste doğrular).
- Odada emoji tepkileri.
- Oyun sonu ödülleri: 👑 Şampiyon, ⚡ Şimşek, 🎯 Keskin nişancı, 🔥 Alev alev, 🍀 Şans bir dahakine, 🥄 Tahta kaşık, 🌟 Takım oyuncusu.
- 📤 Sonucu paylaş.
- Soru tekrarı yok: her telefon gördüğü soruları hatırlar.
- Karışık modda kategoriler soru sayısıyla orantılı gelir.
- 🚩 "Bu soruda hata mı var?" bildirme butonu.
- Soru arası geçiş süresi tekli ve odada seçilebilir (5-9 sn, varsayılan 9). Cevap ekranında sayaç ve "Sonraki ⏭" düğmesi ekranın altına sabit.
- Bayrak emojisini gösteremeyen cihazlarda Bayraklar kategorisi gizlenir.
- Memleket sorularında il adı etiket olarak gösterilmez.

## 29 Kasım'da yapılanlar (soru bankası)

Claude Batch API ile (Max planın aylık API kredisinden, ~15 $):
- 7.507 sorunun tamamı Opus ile kontrol edildi: ~590 düzeltme (bilgi hatası, ele veren uzun şık, yazım, ikinci doğru sayılabilecek şık).
- 10 gerçek tekrar ve 1 hatalı Gündem sorusu silindi.
- Her soruya **`z`** (zorluk) ve **`c`** (çocuğa uygun) alanları eklendi.
- 6 yeni kategori ve Müzik/Emoji ek soruları eklendi (toplam 571 yeni soru), menüye (`CATS`, `PROV`) işlendi.
- Gündem kategorisi web kaynaklarıyla tek tek doğrulandı (29 Kasım itibarıyla hepsi doğru).

## Kategoriler (7.934 soru)

| Kod | Kategori | Soru |
|---|---|---|
| L | 🏡 Memleket (81 il) | 2.724 |
| C | 🌍 Coğrafya | 709 |
| N | ➗ Matematik | 485 |
| Q | 🇬🇧 İngilizce | 428 |
| G | 🧠 Genel kültür | 316 |
| V | 📜 Tarih | 265 |
| B | 🧬 Biyoloji | 237 |
| E | 📚 Edebiyat | 235 |
| H | ✍️ Türkçe | 226 |
| K | 🕵️ Sözel mantık | 78 (karışık modda yalnızca 30 sn'lik oyunlarda gelir; Günün Yarışması'nda yok) |
| O | 🏰 Osmanlı | 199 |
| A | 🚩 Bayraklar | 196 |
| R | 🎵 Müzik | 189 |
| P | ⚽ Spor | 176 |
| I | ☪️ İslam & dini | 170 |
| F | 🔬 Fen | 166 |
| Z | 🧩 Mantık & aldatmaca | 139 |
| W | 💰 Milyoner | 134 |
| S | 🎬 Sinema | 131 |
| D | 🥇 Türkiye'de ilkler | 110 (yeni) |
| J | 😄 Emoji bulmaca | 109 |
| M | 🍲 Mutfak | 103 |
| T | 🧑‍🎨 Kim bu? | 96 (yeni) |
| U | 🎞️ Yeşilçam | 69 (yeni) |
| a | 🐾 İlginç bilgiler | 68 (yeni; hedef 125'ti) |
| b | 🔤 Anagram | 67 (yeni) |
| Y | 📰 Gündem | 59 |
| X | 🛠️ Meslek bulma | 50 (yeni) |

- **📍 Yöremiz** ayrı bir seçenek: Memleket sorularından Uşak, Afyonkarahisar, Kütahya, Denizli ve çevresi.
- Memleket dağılımı dengesiz: illerde 20 ile 54 arası soru var (Bayburt, Iğdır, Kilis 20).

## Soru biçimi

`index.html` içinde tek satırlık `const Q=[...]` dizisi (JSON):

```js
{p:"C", q:"Soru metni", o:["Doğru cevap","Yanlış 1","Yanlış 2","Yanlış 3"], e:"Açıklama", t:"Uşak", z:2, c:1}
```

- `p`: kategori kodu. `o[0]` her zaman doğru cevap; oyun şıkları kendisi karıştırır.
- `t` isteğe bağlı: Memleket sorularında il adı.
- `z`: zorluk — 1 kolay (3.590), 2 orta (3.680), 3 zor (~790).
- `c`: 1 ise çocuğa uygun. **Dikkat:** soruların %95'i `c:1` işaretli, tek başına ayırt edici değil. Çocuk modu için `z===1 && c===1` kullan (≈3.590 soru).
- Bayrak soruları: `"🇹🇷\nBu bayrak hangi ülkeye aittir?"`; ilk satır büyük bayrak olarak gösterilir.
- Anagram soruları: `"🔤 LEKAP\nBu harflerle hangi kelime yazılır?"` (şu an düz metin olarak görünüyor; istenirse `fmtQ` içinde büyük gösterilebilir).
- Oyun kodu `z` ve `c` alanlarını **henüz kullanmıyor**.

## Teknik notlar

- Firebase compat SDK 10.12.2.
- Oda yapısı: `rooms/{kod}/state` (oda sahibi yönetir) ve `rooms/{kod}/players/{id}`. Saat senkronu `.info/serverTimeOffset` ile.
- localStorage: `by_seen` (görülen sorular), `by_best_{n}` (rekorlar), `by_daily_{tarih}` (Günün Yarışması).
- Soru kimliği = soru metni + doğru cevaptan FNV hash. Metni ya da doğru cevabı değişen sorular telefonlarda "görülmemiş" sayılır.
- Uygulama her açılışta 1,5 MB indiriyor (sorular HTML'e gömülü, SW ağ öncelikli). İleride soruları ayrı `questions.json` dosyasına alıp önbellekten yüklemek mobil veriyi azaltır.

## Soru bankası aracı (`tools/soru_araci.py`)

API kredisiyle (Claude Code limitinden değil) toplu soru işleri için. Kullanıcının bilgisayarında PowerShell'den çalışır:

```
pip install anthropic
$env:ANTHROPIC_API_KEY="..."
python soru_araci.py index.html
```

- Kontrol + etiketleme + yeni soru üretimi + üretilenlerin kontrolü yapar; çıktı `cikti/index.html`, `cikti/rapor.md`, `cikti/inceleme.csv`.
- Yarıda kalırsa aynı komut kaldığı yerden devam eder (`calisma/durum.json`).
- Yeni bir iş için yeniden çalıştırmadan önce `calisma` klasörünü silmek ya da aracı yeni işe göre düzenlemek gerekir. Üretilecek kategoriler dosyanın başındaki `YENI` ve `BUYUT` sözlüklerinde.

## 29 Kasım gecesi yapılanlar (kod)

- 🏆 Haftalık lig, 🤝 Takım modu, 🥊 Rekabet modu, Eşli → Karşı Karşıya, açılıştaki titreme düzeltmesi.
- 🚪 Ayrılma düğmesi, ⚡ Hızlı tur, 🧒 Çocuk modu, 🎯 Bahis jokeri, 💎 Az bilinen bonusu, odaya 30 kişi sınırı (ayrıntılar "Özellikler"de).
- Jokerler artık oda sahibinde/tekli modda da her yeni oyunda sıfırlanıyor (önceden "Tekrar oyna" sonrası kullanılmış kalıyordu).

## 29 Kasım akşamı yapılanlar (kod)

- **28 Kasım değişikliği:** Sözel mantıktan 125 karakterden uzun 133 soru silindi (211 → 78). `buildOrder(cat,n,t)`: karışık modda K yalnızca `t===30` iken gelir. `dailyOrder` havuzundan K çıkarıldı.
- **Geçiş süresi:** ayarlarda "Sonraki soruya geçiş: 5/6/7/8/9 sn" (`set.g`, varsayılan 9; yalnızca tekli ve oda, eşli modda yok). Cevap ekranı süresi `S.rv` ile herkese gider.
- **Sabit alt çubuk:** cevap ekranında sayaç çubuğu ve "Sonraki ⏭" düğmesi (`.nxdock`, `position:sticky`) ekranın altında durur. Bunun için `html,body` için `overflow-x:clip` eklendi (`hidden` sticky'yi bozuyordu).

## PLAN (öneri sırası) — 29 Kasım öğleden sonra

### 1. 🧒 Çocuk Modu ana ekrana (kod, ~15 dk)
- Ana ekranda ayrı büyük kart: "🧒 Çocuk Modu". Tıklayınca çocuk ekranı açılır: 🙋 Tekli, ⚔️ Karşı Karşıya, 👥 Oda (kuzenlerle).
- Çocuk modunda yalnızca çocuk soruları; sade ayarlar (soru sayısı 10/15, süre 20/30 sn), bahis jokeri ve az bilinen bonusu yok.
- Konu listesinden "Çocuk" kalkar. 🛠️ Meslek bulma yalnızca çocuk modunda.

### 2. ⚙️ Ayar ekranını sadeleştirme (kod, ~30 dk)
Sorun: 30 konu + 6 ayar satırı alt alta, "çarşaf gibi".
- **Konu:** tek satır kart ("🎲 Karışık • Değiştir ›"). Basınca ayrı konu seçme ekranı: konular gruplu kutucuklar halinde
  (Popüler: Karışık, Memleket, Yöremiz, Genel kültür, Milyoner • Tarih & Coğrafya • Bilim • Kültür & Sanat • Dil & Bulmaca • Eğlence & Spor).
- **Temel ayarlar** tek kartta, yan yana bölmeli düğmeler: Soru sayısı, Süre.
- **"Daha fazla ayar ▾"** (kapalı başlar): geçiş süresi, oyun türü (takım), konu seçimi (rekabet).
- Altta sabit özet + Başla düğmesi ("Karışık • 10 soru • 20 sn ▶ Başla").

### 3. 📚 Soru kalitesi (API aracı + kod)
Durum: 7.934 sorunun 3.590'ı (%45) "kolay"; İngilizce %98, Anagram %85, Meslek %82, Türkçe %77, Matematik %73, Emoji %72 kolay.
- **3a. Hemen (kod):** yetişkin modlarında (Karışık, Rekabet, Günün Yarışması) kolay sorular ~%20 ile sınırlı; tek konu seçilince önce orta/zor.
- **3b. Yeniden etiketleme (API, ~2-4 $):** her soruya `k:1` = "çocuk düzeyi / fazla bariz" etiketi → yalnızca çocuk modunda çıkar. Ayrıca "zayıf soru" işareti (sıkıcı, bariz şıklı, belirsiz) → silinir ya da düzeltilir.
- **3c. Kaliteli yeni sorular (API, ~5-10 $):** ölçüt: "aa bunu duymuştum" dedirten, şıkları akla yatkın; her soru ikinci kez kontrol edilir. Önce boşalan konular; hedef her konuda en az 150 orta/zor soru.
- **3d.** Sonuçlar depoya işlenir, sayılar ve dağılım DURUM'a yazılır.

### 4. Sonra
- Haftalık lig için Firebase'de ayrı, sıkı kural.
- Soruları ayrı `questions.json` dosyasına almak (açılışta 1,5 MB indirmesin).
- Diğer olası adımlar (aşağıda).

## Diğer olası adımlar

- Soru bankası (API aracıyla, ~birkaç $ her biri): Emoji bulmacayı ve İlginç bilgileri tamamlamak; az sorulu illeri en az 34'e çıkarmak (~360 soru); K silinince yerine kısa sözel mantık soruları; 💡 ipucu jokeri için her soruya ipucu.
- Firebase'de `rooms/_rapor` altındaki hatalı soru bildirimlerini düzeltmek.
- Gündem kategorisini düzenli güncellemek (web araması gerekir).
- Uygulama mağazaları: Google Play (tek seferlik 25 $, 14 gün boyunca 12 test kullanıcısı şartı) ve App Store (yıllık 99 $).
