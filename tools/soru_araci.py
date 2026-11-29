#!/usr/bin/env python3
"""
Bilgi Yarışması — soru bankası aracı (Claude Batch API)

Tek komut:
    python soru_araci.py index.html

Ne yapar:
  1. Tüm soruları Opus ile kontrol eder: doğruluk, ele veren şıklar, yazım,
     zorluk (1-3) ve çocuğa uygunluk etiketi.
  2. Yeni kategorilerin ve Müzik/Emoji ek sorularını üretir.
  3. Üretilen yeni soruları ikinci bir turda aynı şekilde kontrol eder.
  4. Sonuçları uygular: cikti/index.html, cikti/rapor.md, cikti/inceleme.csv

Komut yarıda kesilirse aynı komutu tekrar çalıştırın; kaldığı yerden devam eder
(gönderilmiş işleri yeniden göndermez, yeniden para harcamaz).

Gereken: pip install anthropic   ve   ANTHROPIC_API_KEY ortam değişkeni.
"""
import csv, datetime, difflib, json, os, re, sys, time, unicodedata

MODEL = "claude-opus-5-5"
PARCA = 20                      # bir istekte kontrol edilen soru sayısı
CALISMA = "calisma"
CIKTI = "cikti"
BUGUN = datetime.date.today().isoformat()

# ---------- yeni kategoriler (DURUM.md, madde 7) + mevcutları büyütme ----------
YENI = {
    "D": ("🥇 Türkiye'de ilkler", 100,
          "Türkiye'de veya Türk tarihinde 'ilk' olan kişiler, kurumlar, olaylar ve icatlar "
          "(ilk kadın pilot, ilk TV yayını, ilk üniversite, ilk Türk astronot vb.)."),
    "T": ("🧑‍🎨 Kim bu?", 100,
          "2-3 kısa ipucuyla ünlü bir Türk veya dünya şahsiyetini bulma (bilim insanı, sanatçı, "
          "sporcu, tarihî kişi). Soru 'Kim bu?' ile biter. Şıklar kişi adlarıdır. Yaşayan "
          "siyasetçiler hakkında övgü ya da yergi içeren ifade kullanma."),
    "U": ("🎞️ Yeşilçam", 70,
          "1950-1990 arası Türk sineması: filmler, oyuncular, yönetmenler, karakterler. "
          "Replik alıntısı kullanacaksan 8 kelimeyi geçmesin."),
    "X": ("🛠️ Meslek bulma", 50,
          "Ne iş yaptığı anlatılan mesleği bulma ('Bu kişi ... . Mesleği nedir?'). "
          "Çocukların da bilebileceği meslekler ağırlıklı olsun."),
    "a": ("🐾 İlginç bilgiler", 125,
          "Hayvanlar ve doğa hakkında şaşırtıcı ama bilimsel olarak kesin doğru bilgiler. "
          "Şehir efsanesi ya da tartışmalı bilgi kullanma."),
    "b": ("🔤 Anagram", 70, "ANAGRAM"),
}
BUYUT = {
    "R": (100, "Müzik: Türk ve dünya müziği, çalgılar, besteciler, şarkıcılar, gruplar, albümler. "
               "Şarkı sözü alıntılama."),
    "J": (100, "Emoji bulmaca: emoji dizisiyle atasözü, deyim, film, kelime veya meslek bulma. "
               "Soru metni emojilerle başlar, ardından kısa soru gelir "
               "(örn. '☕ 4️⃣0️⃣ 🗓️ Hangi atasözü?')."),
}
BENZER_KATEGORI = {"U": "S"}     # Yeşilçam soruları Sinema'dakileri tekrar etmesin

KONTROL_TALIMAT = f"""Sen Türkçe bir bilgi yarışması uygulamasının deneyimli editörüsün. Bugünün tarihi: {BUGUN}.
Sana JSON dizisi olarak sorular gelecek. Alanlar: id, p (kategori), q (soru), o (4 şık), e (açıklama), t (varsa il).
Her soruda o[0] DOĞRU cevaptır, diğer üç şık yanlıştır. Oyun şıkları kendisi karıştırır.

Her soru için şunları değerlendir:
1. Doğruluk: o[0] gerçekten doğru mu? Yanlış şıklardan biri de doğru sayılabilir mi? Soru tek anlamlı mı? Açıklama doğru mu?
2. Ele verme: Doğru cevap diğer şıklardan belirgin şekilde uzun/ayrıntılıysa ya da dil bilgisi ipucu veriyorsa şıkları dengele (doğru cevabı kısalt veya yanlışları benzer uzunluğa getir). Anlamı değiştirme.
3. Yazım: Belirgin yazım/noktalama hatası varsa düzelt. Üslup değişikliği yapma.
4. Zorluk (z): 1 = kolay (ortaokul öğrencisi bilir), 2 = orta, 3 = zor.
5. Çocuk (c): 8-12 yaş bir çocuk için konu ve dil olarak uygun ve anlaşılır mı? true/false.

Kurallar:
- Emin olmadığın bir bilgiyi hatalı sayma; durum "belirsiz" de ve notta nedenini yaz.
- Düzeltmede o[0] yine doğru cevap olmalı; 4 şık birbirinden farklı olmalı.
- Bayrak sorularında (p = "A") q alanını aynen bırak.
- Düzeltme gerekmiyorsa duzeltme = null.
- tur: "hata" (bilgi yanlış/eksik), "denge" (ele veren şık), "yazim", ya da null.

YALNIZCA JSON dizisi döndür, başka hiçbir şey yazma. Her soru için bir nesne, aynı id ile:
[{{"id": 0, "z": 1, "c": true, "durum": "dogru", "guven": "yuksek", "tur": null, "not": "", "duzeltme": null}}]
durum: "dogru" | "hatali" | "belirsiz";  guven: "yuksek" | "orta" | "dusuk"
duzeltme: null ya da {{"q": "...", "o": ["doğru", "yanlış", "yanlış", "yanlış"], "e": "..."}}"""

URET_TALIMAT = f"""Sen Türkçe bir bilgi yarışması uygulaması için soru yazan deneyimli bir editörsün. Bugünün tarihi: {BUGUN}.
Kurallar:
- Her soru 4 şıklı; o[0] DOĞRU cevap, diğer üçü makul ama kesinlikle yanlış.
- Yalnızca kesin, doğrulanabilir bilgiler. Zamanla değişebilecek ("şu anki", "en son") veya tartışmalı bilgi kullanma.
- Soru metni kısa olsun (en fazla 120 karakter). Şıklar kısa olsun.
- Doğru cevap diğer şıklardan uzun ya da daha ayrıntılı OLMASIN; şıklar benzer uzunlukta ve aynı türden olsun.
- Sorular birbirini ve verilen mevcut soruları tekrar etmesin; konu çeşitliliği olsun.
- Kolay, orta ve zor sorular karışık olsun.
- e: doğru cevabı açıklayan 1-2 cümlelik ilginç bir bilgi.
- z: zorluk 1/2/3; c: 8-12 yaş çocuğa uygunsa true.
YALNIZCA JSON dizisi döndür, başka hiçbir şey yazma:
[{{"q": "...", "o": ["doğru", "yanlış", "yanlış", "yanlış"], "e": "...", "z": 2, "c": true}}]"""

ANAGRAM_TALIMAT = URET_TALIMAT + """

BU KATEGORİ ANAGRAM. Her soru için q yerine "k" alanı ver: Türkçe bir kelimenin harflerinin karıştırılmış hâli (BÜYÜK harf, boşluksuz).
o[0] o kelimenin kendisi (BÜYÜK harf); diğer 3 şık aynı uzunlukta ama bu harflerle YAZILAMAYAN gerçek kelimeler.
Kelimeler 4-8 harfli, bilinen, günlük Türkçe kelimeler olsun. Harfleri iki kez kontrol et.
Biçim: [{"k": "LEKAP", "o": ["KAPLE", "...", "...", "..."], "e": "...", "z": 1, "c": true}]"""


# ================= yardımcılar =================
def norm(s):
    s = unicodedata.normalize("NFKD", str(s).lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"[^\w]+", " ", s).strip()

def tr_upper(s):
    return str(s).replace("i", "İ").replace("ı", "I").upper()

def harfler(s):
    return sorted(tr_upper(re.sub(r"\s+", "", s)))

def json_ayikla(metin):
    """Model cevabından ilk JSON dizisini çıkarır."""
    metin = re.sub(r"^```(?:json)?|```$", "", metin.strip(), flags=re.M).strip()
    bas = metin.find("[")
    if bas < 0:
        raise ValueError("JSON dizisi bulunamadı")
    try:
        return json.loads(metin[bas:metin.rfind("]") + 1])
    except json.JSONDecodeError:
        # cevap uzunluk sınırında kesildiyse: son tam nesneye kadar kurtar
        kes = metin.rfind("}")
        if kes < bas:
            raise
        return json.loads(metin[bas:kes + 1] + "]")

def gecerli_soru(q, o):
    return (isinstance(q, str) and q.strip() and isinstance(o, list) and len(o) == 4
            and all(isinstance(x, str) and x.strip() for x in o)
            and len({norm(x) for x in o}) == 4)

def oku_html(yol):
    html = open(yol, encoding="utf-8").read()
    m = re.search(r"^const Q=(\[.*\]);\s*$", html, flags=re.M)
    if not m:
        sys.exit("index.html içinde 'const Q=[...]' satırı bulunamadı.")
    return html, json.loads(m.group(1)), m

def kaydet_json(ad, veri):
    with open(os.path.join(CALISMA, ad), "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)

def yukle_json(ad, varsayilan=None):
    yol = os.path.join(CALISMA, ad)
    if not os.path.exists(yol):
        return varsayilan
    return json.load(open(yol, encoding="utf-8"))


# ================= istekleri hazırlama =================
def kontrol_istekleri(sorular, onek):
    """sorular: [(id, soru_dict)] -> batch istekleri"""
    istekler = []
    for i in range(0, len(sorular), PARCA):
        parca = [dict(id=k, **{a: v for a, v in s.items() if a in ("p", "q", "o", "e", "t")})
                 for k, s in sorular[i:i + PARCA]]
        istekler.append({
            "custom_id": f"{onek}-{i // PARCA}",
            "params": {
                "model": MODEL, "max_tokens": 8000, "system": KONTROL_TALIMAT,
                "messages": [{"role": "user", "content": json.dumps(parca, ensure_ascii=False)}],
            },
        })
    return istekler

def uretim_istekleri(Q):
    istekler = []
    for kod, (ad, adet, tarif) in YENI.items():
        if tarif == "ANAGRAM":
            sistem, icerik = ANAGRAM_TALIMAT, f"{adet} anagram sorusu yaz."
        else:
            sistem = URET_TALIMAT
            icerik = f"Kategori: {ad}\nTarif: {tarif}\n{adet} soru yaz."
            if kod in BENZER_KATEGORI:
                mevcut = [q["q"] for q in Q if q["p"] == BENZER_KATEGORI[kod]]
                icerik += "\n\nBunları tekrar etme (mevcut sorular):\n" + "\n".join(mevcut)
        istekler.append({"custom_id": f"uret-{kod}", "params": {
            "model": MODEL, "max_tokens": 32000, "system": sistem,
            "messages": [{"role": "user", "content": icerik}]}})
    for kod, (adet, tarif) in BUYUT.items():
        mevcut = [q["q"] for q in Q if q["p"] == kod]
        icerik = (f"Kategori tarifi: {tarif}\n{adet} YENİ soru yaz.\n\n"
                  "Bunları tekrar etme (mevcut sorular):\n" + "\n".join(mevcut))
        istekler.append({"custom_id": f"uret-{kod}", "params": {
            "model": MODEL, "max_tokens": 32000, "system": URET_TALIMAT,
            "messages": [{"role": "user", "content": icerik}]}})
    return istekler


# ================= batch işlemleri =================
def istemci():
    try:
        import anthropic
    except ImportError:
        sys.exit("Önce şunu çalıştırın:  pip install anthropic")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY ortam değişkeni ayarlı değil.")
    return anthropic.Anthropic()

def gonder(client, istekler, ad):
    durum = yukle_json("durum.json", {})
    if ad in durum:
        return durum[ad]
    b = client.messages.batches.create(requests=istekler)
    durum[ad] = b.id
    kaydet_json("durum.json", durum)
    print(f"  {ad}: {len(istekler)} istek gönderildi (batch {b.id})")
    return b.id

def bekle_ve_al(client, batch_id, ad):
    dosya = f"{ad}_sonuc.json"
    hazir = yukle_json(dosya)
    if hazir is not None:
        return hazir
    print(f"  {ad} işleniyor. Genelde 1 saatten kısa sürer; bu pencereyi kapatmayın "
          "(kapatırsanız aynı komutla devam edebilirsiniz).")
    while True:
        b = client.messages.batches.retrieve(batch_id)
        c = b.request_counts
        print(f"    {time.strftime('%H:%M')}  bitti: {c.succeeded + c.errored + c.expired + c.canceled}"
              f" / {c.processing + c.succeeded + c.errored + c.expired + c.canceled}", flush=True)
        if b.processing_status == "ended":
            break
        time.sleep(60)
    sonuc = {}
    for r in client.messages.batches.results(batch_id):
        if r.result.type == "succeeded":
            metin = "".join(p.text for p in r.result.message.content if p.type == "text")
            sonuc[r.custom_id] = {"ok": True, "metin": metin,
                                  "kesildi": r.result.message.stop_reason == "max_tokens"}
        else:
            sonuc[r.custom_id] = {"ok": False, "metin": str(r.result.type)}
    kaydet_json(dosya, sonuc)
    return sonuc


# ================= sonuçları çözümleme =================
def kontrol_coz(sonuc, beklenen_idler):
    """-> {id: değerlendirme}, başarısız_idler"""
    cikti = {}
    for cid, r in sonuc.items():
        if not r["ok"]:
            continue
        try:
            for d in json_ayikla(r["metin"]):
                if isinstance(d, dict) and "id" in d:
                    try:
                        cikti[int(d["id"])] = d
                    except (TypeError, ValueError):
                        pass
        except (ValueError, json.JSONDecodeError):
            pass
    eksik = [i for i in beklenen_idler if i not in cikti]
    return cikti, eksik

def uretim_coz(sonuc, Q):
    var_olan = {(norm(q["q"]), norm(q["o"][0])) for q in Q}
    yeni, reddedilen = [], []
    for cid, r in sonuc.items():
        kod = cid.split("-", 1)[1]
        if not r["ok"]:
            reddedilen.append((kod, "istek başarısız", r["metin"]))
            continue
        try:
            liste = json_ayikla(r["metin"])
        except (ValueError, json.JSONDecodeError):
            reddedilen.append((kod, "cevap çözümlenemedi" + (" (kesildi)" if r.get("kesildi") else ""), ""))
            continue
        for s in liste:
            if not isinstance(s, dict):
                continue
            o = s.get("o")
            if kod == "b":
                k = tr_upper(s.get("k", ""))
                if not (isinstance(o, list) and o and harfler(k) == harfler(o[0])):
                    reddedilen.append((kod, "anagram harfleri tutmuyor", json.dumps(s, ensure_ascii=False)))
                    continue
                if norm(k) == norm(o[0]):
                    reddedilen.append((kod, "harfler karışmamış", k))
                    continue
                if any(harfler(x) == harfler(k) for x in o[1:] if isinstance(x, str)):
                    reddedilen.append((kod, "yanlış şık da anagram", json.dumps(s, ensure_ascii=False)))
                    continue
                q = f"🔤 {k}\nBu harflerle hangi kelime yazılır?"
                o = [tr_upper(x) for x in o]
            else:
                q = s.get("q")
            if not gecerli_soru(q, o):
                reddedilen.append((kod, "biçim hatalı", json.dumps(s, ensure_ascii=False)))
                continue
            anahtar = (norm(q), norm(o[0]))
            if anahtar in var_olan:
                reddedilen.append((kod, "zaten var", q))
                continue
            var_olan.add(anahtar)
            soru = {"p": kod, "q": q.strip(), "o": [x.strip() for x in o],
                    "e": str(s.get("e", "")).strip()}
            yeni.append(soru)
    return yeni, reddedilen


# ================= uygulama =================
def tekrarlari_bul(Q):
    """Aynı soru + aynı (benzer) doğru cevap + çoğunlukla aynı şıklar -> sonrakiler silinir."""
    gruplar = {}
    for i, q in enumerate(Q):
        gruplar.setdefault(norm(q["q"]), []).append(i)
    sil = set()
    for idler in gruplar.values():
        tut = []
        for i in idler:
            a = norm(Q[i]["o"][0])
            ayni = False
            for k in tut:
                b = norm(Q[k]["o"][0])
                cevap_benzer = a == b or a in b or b in a or difflib.SequenceMatcher(None, a, b).ratio() >= .75
                ortak_sik = len({norm(x) for x in Q[i]["o"][1:]} & {norm(x) for x in Q[k]["o"][1:]})
                if cevap_benzer and (len(idler) <= 3 or ortak_sik >= 2):
                    ayni = True
                    break
            (sil.add(i) if ayni else tut.append(i))
    return sil

def duzeltme_uygula(soru, d):
    """Değerlendirmeyi soruya uygular. -> (uygulandi_mi, neden)"""
    duz = d.get("duzeltme")
    if not isinstance(duz, dict):
        return False, ""
    q = soru["q"] if soru["p"] == "A" else duz.get("q", soru["q"])
    o = duz.get("o", soru["o"])
    if not gecerli_soru(q, o):
        return False, "düzeltme biçimi hatalı"
    tur, guven, durum = d.get("tur"), d.get("guven"), d.get("durum")
    otomatik = (tur in ("denge", "yazim") and guven in ("yuksek", "orta")) or \
               (tur == "hata" and durum == "hatali" and guven == "yuksek")
    if not otomatik:
        return False, "elle incelenmeli"
    soru["q"], soru["o"] = q.strip(), [x.strip() for x in o]
    if isinstance(duz.get("e"), str) and duz["e"].strip():
        soru["e"] = duz["e"].strip()
    return True, ""

def etiketle(soru, d):
    if d.get("z") in (1, 2, 3):
        soru["z"] = d["z"]
    if isinstance(d.get("c"), bool):
        soru["c"] = 1 if d["c"] else 0

def kategorileri_ekle(html, kodlar):
    """CATS ve PROV dizilerine yeni kategorileri ekler (yoksa)."""
    for kod in kodlar:
        ad = YENI[kod][0]
        cats = re.search(r"^const CATS=.*$", html, flags=re.M).group(0)
        if f'["{kod}",' not in cats:
            html = html.replace(cats, cats.replace('["Y","📰 Gündem"]];', f'["{kod}","{ad}"],["Y","📰 Gündem"]];', 1), 1)
        prov = re.search(r"^const PROV=\{.*\};$", html, flags=re.M).group(0)
        if not re.search(rf'[{{,]{kod}:"', prov):
            duz_ad = ad.split(" ", 1)[1]
            html = html.replace(prov, prov[:-2] + f',{kod}:"{duz_ad}"' + "};", 1)
    return html

def uygula(yol, Q, html, eslesme, kontrol1, yeni, kontrol2, reddedilen):
    os.makedirs(CIKTI, exist_ok=True)
    rapor_satir, inceleme = [], []
    sayac = {"duzeltildi": 0, "incele": 0, "hatali_kaldi": 0, "etiket": 0, "silinen_tekrar": 0,
             "yeni_eklendi": 0, "yeni_elendi": 0}

    def isle(soru, d, kaynak):
        etiketle(soru, d)
        if "z" in soru:
            sayac["etiket"] += 1
        eski = json.dumps({"q": soru["q"], "o": soru["o"]}, ensure_ascii=False)
        ok, neden = duzeltme_uygula(soru, d)
        if ok:
            sayac["duzeltildi"] += 1
            inceleme.append([kaynak, soru["p"], "OTOMATİK DÜZELTİLDİ", d.get("tur"), d.get("guven"),
                             d.get("not", ""), eski, json.dumps({"q": soru["q"], "o": soru["o"]}, ensure_ascii=False)])
        elif d.get("durum") in ("hatali", "belirsiz") or neden:
            sayac["incele"] += 1
            inceleme.append([kaynak, soru["p"], "İNCELE: " + (d.get("durum") or ""), d.get("tur"), d.get("guven"),
                             d.get("not", ""), eski,
                             json.dumps(d.get("duzeltme"), ensure_ascii=False) if d.get("duzeltme") else ""])
        return ok

    # 1) mevcut sorular
    for i, soru in enumerate(Q):
        if i in kontrol1:
            isle(soru, kontrol1[i], f"#{i}")
    # 2) tekrarlar
    sil = tekrarlari_bul(Q)
    sayac["silinen_tekrar"] = len(sil)
    for i in sorted(sil):
        inceleme.append([f"#{i}", Q[i]["p"], "TEKRAR SİLİNDİ", "", "", "", Q[i]["q"], Q[i]["o"][0]])
    Q2 = [q for i, q in enumerate(Q) if i not in sil]
    # 3) yeni sorular: yalnızca ikinci kontrolden "dogru" çıkanlar eklenir
    for j, soru in enumerate(yeni):
        d = kontrol2.get(j)
        if d is None or d.get("durum") != "dogru":
            sayac["yeni_elendi"] += 1
            reddedilen.append((soru["p"], "kontrolden geçmedi: " + (d or {}).get("not", "sonuç yok"), soru["q"]))
            continue
        isle(soru, d, f"yeni-{soru['p']}")
        Q2.append(soru)
        sayac["yeni_eklendi"] += 1

    # yaz
    yeni_satir = "const Q=" + json.dumps(Q2, ensure_ascii=False, separators=(",", ":")) + ";"
    yeni_html = html[:eslesme.start()] + yeni_satir + html[eslesme.end():]
    yeni_html = kategorileri_ekle(yeni_html, sorted({q["p"] for q in Q2} & set(YENI)))
    with open(os.path.join(CIKTI, "index.html"), "w", encoding="utf-8") as f:
        f.write(yeni_html)
    with open(os.path.join(CIKTI, "inceleme.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Kaynak", "Kategori", "İşlem", "Tür", "Güven", "Not", "Eski hâli", "Yeni hâli / öneri"])
        w.writerows(inceleme)
    with open(os.path.join(CIKTI, "elenen_yeni_sorular.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Kategori", "Neden", "Ayrıntı"])
        w.writerows(reddedilen)

    kat = {}
    for q in Q2:
        kat[q["p"]] = kat.get(q["p"], 0) + 1
    cocuk = sum(1 for q in Q2 if q.get("c") == 1)
    zor = {z: sum(1 for q in Q2 if q.get("z") == z) for z in (1, 2, 3)}
    rapor = f"""# Soru bankası raporu ({BUGUN})

| | |
|---|---|
| Önceki soru sayısı | {len(Q):,} |
| Yeni soru sayısı | {len(Q2):,} |
| Otomatik düzeltilen | {sayac['duzeltildi']:,} |
| Elle incelenmesi gereken | {sayac['incele']:,} (inceleme.csv) |
| Silinen tekrar | {sayac['silinen_tekrar']:,} |
| Eklenen yeni soru | {sayac['yeni_eklendi']:,} |
| Elenen yeni soru | {len(reddedilen):,} (elenen_yeni_sorular.csv) |
| Zorluk etiketi | kolay {zor[1]:,} · orta {zor[2]:,} · zor {zor[3]:,} |
| Çocuğa uygun | {cocuk:,} |

## Kategoriler
| Kod | Soru |
|---|---|
""" + "\n".join(f"| {k} | {v:,} |" for k, v in sorted(kat.items(), key=lambda x: -x[1])) + """

## Soru biçimine eklenen alanlar
- `z`: zorluk (1 kolay, 2 orta, 3 zor)
- `c`: 1 ise 8-12 yaş çocuğa uygun
Oyun kodu bu alanları henüz kullanmıyor; Çocuk modu ve Hızlı tur için hazır.
Yeni kategoriler `CATS` ve `PROV` listelerine eklendi.
"""
    with open(os.path.join(CIKTI, "rapor.md"), "w", encoding="utf-8") as f:
        f.write(rapor)
    print("\n" + rapor)
    print(f"Dosyalar '{CIKTI}' klasöründe. Kontrol edip cikti/index.html'i depoya yükleyin.")


# ================= ana akış =================
def main():
    if len(sys.argv) < 2:
        sys.exit("Kullanım: python soru_araci.py index.html")
    yol = sys.argv[1]
    os.makedirs(CALISMA, exist_ok=True)
    html, Q, eslesme = oku_html(yol)
    print(f"{len(Q):,} soru okundu.")
    client = istemci()

    # Tur 1: mevcut soruların kontrolü + yeni soru üretimi
    tum = list(enumerate(Q))
    b1 = gonder(client, kontrol_istekleri(tum, "k1") + uretim_istekleri(Q), "tur1")
    s1 = bekle_ve_al(client, b1, "tur1")
    kontrol1, eksik1 = kontrol_coz({k: v for k, v in s1.items() if k.startswith("k1-")}, range(len(Q)))
    yeni, reddedilen = uretim_coz({k: v for k, v in s1.items() if k.startswith("uret-")}, Q)
    print(f"  Tur 1: {len(kontrol1):,} soru değerlendirildi, {len(eksik1)} eksik; {len(yeni)} yeni soru üretildi.")

    # Tur 2: yeni soruların kontrolü + tur 1'de eksik kalanların tekrarı
    istek2 = kontrol_istekleri(list(enumerate(yeni)), "k2")
    if eksik1:
        istek2 += kontrol_istekleri([(i, Q[i]) for i in eksik1], "k1t")
    kaydet_json("yeni_sorular.json", yeni)
    s2 = bekle_ve_al(client, gonder(client, istek2, "tur2"), "tur2") if istek2 else {}
    kontrol2, _ = kontrol_coz({k: v for k, v in s2.items() if k.startswith("k2-")}, range(len(yeni)))
    tekrar, _ = kontrol_coz({k: v for k, v in s2.items() if k.startswith("k1t-")}, eksik1)
    kontrol1.update(tekrar)

    uygula(yol, Q, html, eslesme, kontrol1, yeni, kontrol2, reddedilen)


if __name__ == "__main__":
    main()
