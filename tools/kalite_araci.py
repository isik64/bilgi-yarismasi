#!/usr/bin/env python3
"""
Bilgi Yarışması — soru kalitesi aracı (Claude Batch API, %50 indirimli toplu işlem)

Tek komut (PowerShell):
    python kalite_araci.py index.html

Üç tur çalışır; her turdan önce soru sayısını ve tahmini maliyeti gösterip onay ister:
  1. AYIKLA  (Opus 5.5): tüm sorular etiketlenir
       k = çocuk düzeyi / fazla bariz (yalnızca Çocuk modunda çıkar)
       g = kalite (1 zayıf, 2 idare eder, 3 iyi), z = zorluk, c = çocuğa uygun
     Zayıf, kesin hatalı ya da hem bariz hem çocuğa uygun olmayan sorular silinir.
  2. ÜRET    (Fable 5.2): her konuya yeni, iyi sorular (varsayılan 100, Genel kültür 250).
  3. KONTROL (Opus 5.5): yeni sorular doğruluk ve kalite kontrolünden geçer;
     her konuda en iyiler eklenir.

Sonuç: cikti/index.html (sitenin EN GÜNCEL hâli indirilip yalnızca soru satırı değiştirilir),
       cikti/rapor.md, cikti/silinenler.csv, cikti/yeni_sorular.csv

Komut yarıda kesilirse aynı komutu tekrar çalıştırın: kaldığı yerden devam eder,
gönderilmiş işleri yeniden göndermez (yeniden para harcamaz).
Baştan başlamak için 'calisma' klasörünü silin.

Gereken: pip install anthropic   ve   ANTHROPIC_API_KEY ortam değişkeni.
"""
import csv, datetime, json, math, os, re, sys, time, unicodedata, urllib.request

# ---------------- ayarlar ----------------
MODEL_AYIKLA = "claude-opus-5-5"
MODEL_URET = "claude-fable-5-2"
MODEL_KONTROL = "claude-opus-5-5"
YENI_ADET = 100                     # her konuya eklenecek yeni soru
ADET_OZEL = {"G": 250}              # konuya özel adet (Genel kültür 250)
FAZLA = 1.25                        # kontrolde elenecekler için fazladan üretim payı
ATLA = {"L", "A", "Y", "X"}         # Memleket (yeterli), Bayraklar (ülke sayısı sınırlı), Gündem (güncel), Meslek (çocuk)
PARCA_AYIKLA = 25                   # bir istekte değerlendirilen soru
PARCA_URET = 25                     # bir istekte üretilen soru
GUNCEL_URL = "https://raw.githubusercontent.com/isik64/bilgi-yarismasi/main/index.html"
CALISMA, CIKTI = "calisma", "cikti"
BUGUN = datetime.date.today().isoformat()
# batch fiyatları ($ / 1M token, %50 indirimli)
FIYAT = {"claude-opus-5-5": (2.0, 10.0), "claude-fable-5-2": (4.0, 20.0)}

TARIF = {
    "G": "Genel kültür: bilim, tarih, coğrafya, sanat, dil, gündelik hayat, icatlar, rekorlar karışık. "
         "Herkesin bildiği klişe sorular OLMASIN; 'bunu duymuştum ama emin değilim' dedirten, "
         "bilgili bir yetişkini düşündüren sorular. Kolay soru yazma; orta ve zor ağırlıklı.",
    "K": "Sözel mantık: kısa bir mantık/akıl yürütme sorusu. Soru metni EN FAZLA 125 karakter.",
    "Z": "Mantık & aldatmaca: dikkatsiz okuyanı yanıltan, cevabı sorunun içinde gizli kısa sorular "
         "(ör. 'Bir çiftçinin 17 koyunu var, 9'u hariç hepsi ölür. Kaç koyun kalır?').",
    "N": "Matematik: kafadan çözülebilen ama düşündüren sorular (oran, yüzde, örüntü, kısa problem). "
         "Hesapları iki kez kontrol et.",
    "J": "Emoji bulmaca: emoji dizisiyle atasözü, deyim, film, şarkı, kitap veya kavram bulma. "
         "Soru metni emojilerle başlar, ardından kısa soru gelir (ör. '🐟 🌊 🏠 Hangi film?').",
    "Q": "İngilizce: orta-ileri düzey kelime, deyim (idiom), phrasal verb, eş/zıt anlam, dil bilgisi. "
         "Çok temel kelimeler (apple, dog) OLMASIN.",
    "H": "Türkçe: dil bilgisi, yazım kuralları, anlam bilgisi, deyim ve atasözü anlamları, "
         "sık karıştırılan kelimeler. Ortaokul düzeyinin üstünde olsun.",
    "b": "ANAGRAM",
    "T": "Kim bu?: 2-3 kısa ipucuyla ünlü bir Türk veya dünya şahsiyetini bulma; soru 'Kim bu?' ile biter. "
         "Yaşayan siyasetçiler hakkında övgü/yergi içeren ifade kullanma.",
    "U": "Yeşilçam: 1950-1990 Türk sineması; filmler, oyuncular, yönetmenler, karakterler. "
         "Replik alıntısı 8 kelimeyi geçmesin.",
    "D": "Türkiye'de ilkler: Türkiye'de veya Türk tarihinde 'ilk' olan kişi, kurum, olay ve icatlar.",
    "a": "İlginç bilgiler: hayvanlar ve doğa hakkında şaşırtıcı ama bilimsel olarak kesin doğru bilgiler. "
         "Şehir efsanesi kullanma.",
    "W": "Milyoner: 'Kim Milyoner Olmak İster' tarzı, genel kültür; orta ve zor basamak soruları.",
    "R": "Müzik: Türk ve dünya müziği, çalgılar, besteciler, şarkıcılar, gruplar, albümler. "
         "Şarkı sözü alıntılama.",
}

DEGER_TALIMAT = f"""Sen Türkçe bir bilgi yarışması uygulamasının deneyimli ve titiz editörüsün. Bugünün tarihi: {BUGUN}.
Uygulamayı yetişkin arkadaş grupları oynuyor; ayrıca ayrı bir Çocuk modu var.
Sana JSON dizisi olarak sorular gelecek. Alanlar: id, p (kategori), q (soru), o (4 şık), e (açıklama).
Her soruda o[0] DOĞRU cevaptır, diğer üçü yanlıştır (oyun şıkları kendisi karıştırır).

Her soru için değerlendir:
- k (çocuk düzeyi / fazla bariz): Ortalama bir Türk yetişkinin hiç düşünmeden bildiği, yetişkin için
  sıkıcı derecede kolay sorularda true. Örnekler (true): "Mektup ve paketleri dağıtan meslek?",
  "Türkiye'nin başkenti?", "Kaç gün bir haftadır?", "cat kelimesinin anlamı?". Kolay ama biraz
  düşündüren ya da ilginç bir bilgiye dayanan sorular k=false.
- g (kalite): 3 = iyi (ilginç, öğretici, şıkları akla yatkın, "aa bunu duymuştum" dedirten);
  2 = idare eder; 1 = zayıf (sıkıcı, yanlış şıklar saçma/bariz, belirsiz ya da tartışmalı, kötü yazılmış).
- z (yetişkin için zorluk): 1 = çoğu yetişkin bilir, 2 = orta, 3 = zor.
- c (çocuğa uygun): 8-12 yaş bir çocuk için konu ve dil olarak uygun mu? true/false.
- durum: "dogru" | "hatali" | "belirsiz". o[0] gerçekten doğru mu, başka şık da doğru sayılabilir mi,
  soru tek anlamlı mı? Emin olmadığın bilgiyi hatalı sayma, "belirsiz" de.
- guven: "yuksek" | "orta" | "dusuk" (durum değerlendirmene güvenin)
- not: kısa gerekçe (hatalı/belirsiz/zayıf ise zorunlu, aksi hâlde boş).

YALNIZCA JSON dizisi döndür, başka hiçbir şey yazma. Her soru için bir nesne, aynı id ile:
[{{"id": 0, "k": false, "g": 2, "z": 2, "c": true, "durum": "dogru", "guven": "yuksek", "not": ""}}]"""

URET_TALIMAT = f"""Sen Türkçe bir bilgi yarışması uygulaması için soru yazan, işini çok iyi bilen bir editörsün. Bugünün tarihi: {BUGUN}.
Uygulamayı yetişkin arkadaş grupları oynuyor. Kolay ve klişe sorular oyunu sıkıcı yapıyor; senden İYİ sorular istiyoruz.

İyi soru:
- İlginç bir bilgiye dayanır; bilene "aa bunu biliyorum" dedirtir, bilmeyene bir şey öğretir.
- Ortalama yetişkinin düşünmeden bildiği türden DEĞİLDİR (başkentler, temel meslekler, basit sayılar yok).
- Yanlış şıklar akla yatkındır, aynı türdendir ve doğru cevapla benzer uzunluktadır.
- Kesin, doğrulanabilir bilgiye dayanır. Zamanla değişebilecek ("şu anki", "en son") veya tartışmalı bilgi kullanma.
- Kısadır: soru en fazla 120 karakter, şıklar kısa.

Kurallar:
- Her soru 4 şıklı; o[0] DOĞRU cevap, diğer üçü kesinlikle yanlış. 4 şık birbirinden farklı.
- Doğru cevap diğer şıklardan uzun ya da daha ayrıntılı OLMASIN.
- Sorular birbirini ve verilen mevcut soruları tekrar etmesin; konunun farklı alt alanlarına yayıl.
- Zorluk dağılımı: yaklaşık %25 kolay-ama-ilginç, %50 orta, %25 zor.
- e: doğru cevabı açıklayan 1-2 cümlelik ilginç bilgi.
- z: zorluk 1/2/3; c: 8-12 yaş çocuğa uygunsa true.
YALNIZCA JSON dizisi döndür, başka hiçbir şey yazma:
[{{"q": "...", "o": ["doğru", "yanlış", "yanlış", "yanlış"], "e": "...", "z": 2, "c": false}}]"""

ANAGRAM_TALIMAT = URET_TALIMAT + """

BU KATEGORİ ANAGRAM. Her soru için q yerine "k" alanı ver: Türkçe bir kelimenin harflerinin karıştırılmış hâli (BÜYÜK harf, boşluksuz).
o[0] o kelimenin kendisi (BÜYÜK harf); diğer 3 şık aynı uzunlukta ama bu harflerle YAZILAMAYAN gerçek kelimeler.
Kelimeler 6-9 harfli, bilinen Türkçe kelimeler olsun (çok kısa ve kolay kelimeler değil). Harfleri iki kez kontrol et.
Biçim: [{"k": "ALKEMİT", "o": ["KELİMAT", "...", "...", "..."], "e": "...", "z": 2, "c": true}]"""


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
    metin = re.sub(r"^```(?:json)?|```$", "", metin.strip(), flags=re.M).strip()
    bas = metin.find("[")
    if bas < 0:
        raise ValueError("JSON dizisi bulunamadı")
    try:
        return json.loads(metin[bas:metin.rfind("]") + 1])
    except json.JSONDecodeError:
        kes = metin.rfind("}")
        if kes < bas:
            raise
        return json.loads(metin[bas:kes + 1] + "]")

def gecerli_soru(q, o):
    return (isinstance(q, str) and q.strip() and isinstance(o, list) and len(o) == 4
            and all(isinstance(x, str) and x.strip() for x in o)
            and len({norm(x) for x in o}) == 4)

def soru_satiri(html):
    m = re.search(r"^const Q=(\[.*\]);\s*$", html, flags=re.M)
    if not m:
        sys.exit("index.html içinde 'const Q=[...]' satırı bulunamadı.")
    return m

def kategoriler(html):
    m = re.search(r"^const CATS=(\[.*\]);$", html, flags=re.M)
    return {k: ad for k, ad in json.loads(m.group(1))} if m else {}

def kaydet(ad, veri):
    with open(os.path.join(CALISMA, ad), "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)

def yukle(ad, varsayilan=None):
    yol = os.path.join(CALISMA, ad)
    return json.load(open(yol, encoding="utf-8")) if os.path.exists(yol) else varsayilan

def istek(cid, model, sistem, icerik, max_tokens, effort):
    p = {"model": model, "max_tokens": max_tokens, "system": sistem,
         "messages": [{"role": "user", "content": icerik}],
         "output_config": {"effort": effort}}
    return {"custom_id": cid, "params": p}


# ================= batch =================
def istemci():
    try:
        import anthropic
    except ImportError:
        sys.exit("Önce şunu çalıştırın:  pip install anthropic")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY ortam değişkeni ayarlı değil. Adım 4'e bakın.")
    return anthropic.Anthropic()

def tahmin_et(istekler, model, cikti_tahmini):
    giris = sum(len(r["params"]["system"]) + len(r["params"]["messages"][0]["content"]) for r in istekler) / 2.8
    fi, fo = FIYAT.get(model, (4.0, 20.0))
    alt = giris / 1e6 * fi + cikti_tahmini * 0.7 / 1e6 * fo
    ust = giris / 1e6 * fi + cikti_tahmini * 1.4 / 1e6 * fo
    return alt, ust

def gonder(client, istekler, ad, model, cikti_tahmini, aciklama):
    durum = yukle("durum.json", {})
    if ad in durum:
        return durum[ad]
    alt, ust = tahmin_et(istekler, model, cikti_tahmini)
    print(f"\n=== {aciklama} ===")
    print(f"  Model: {model}   İstek sayısı: {len(istekler)}")
    print(f"  Tahmini maliyet: {alt:.0f} - {ust:.0f} $ (kaba tahmin)")
    cevap = input("  Gönderilsin mi? (e/h): ").strip().lower()
    if cevap not in ("e", "evet", "y", "yes"):
        sys.exit("Durduruldu. Hazır olduğunuzda aynı komutu tekrar çalıştırın.")
    b = client.messages.batches.create(requests=istekler)
    durum[ad] = b.id
    kaydet("durum.json", durum)
    print(f"  Gönderildi (batch {b.id}).")
    return b.id

def bekle_ve_al(client, batch_id, ad):
    dosya = f"{ad}_sonuc.json"
    hazir = yukle(dosya)
    if hazir is not None:
        return hazir
    print(f"  {ad} işleniyor. Genelde 1 saatten kısa sürer; pencereyi kapatmayın "
          "(kapatırsanız aynı komutla devam edebilirsiniz).")
    while True:
        b = client.messages.batches.retrieve(batch_id)
        c = b.request_counts
        bitti = c.succeeded + c.errored + c.expired + c.canceled
        print(f"    {time.strftime('%H:%M')}  bitti: {bitti} / {bitti + c.processing}", flush=True)
        if b.processing_status == "ended":
            break
        time.sleep(60)
    sonuc = {}
    for r in client.messages.batches.results(batch_id):
        if r.result.type == "succeeded":
            msg = r.result.message
            metin = "".join(p.text for p in msg.content if p.type == "text")
            sonuc[r.custom_id] = {"ok": msg.stop_reason != "refusal", "metin": metin,
                                  "kesildi": msg.stop_reason == "max_tokens"}
        else:
            sonuc[r.custom_id] = {"ok": False, "metin": str(r.result.type)}
    kaydet(dosya, sonuc)
    hata = sum(1 for v in sonuc.values() if not v["ok"])
    if hata:
        print(f"  Uyarı: {hata} istek başarısız oldu (o kısımlar atlanır).")
    return sonuc


# ================= turlar =================
def degerlendirme_istekleri(sorular, onek, model, effort):
    """sorular: [(id, soru)]"""
    r = []
    for i in range(0, len(sorular), PARCA_AYIKLA):
        parca = [dict(id=k, **{a: v for a, v in s.items() if a in ("p", "q", "o", "e")})
                 for k, s in sorular[i:i + PARCA_AYIKLA]]
        r.append(istek(f"{onek}-{i // PARCA_AYIKLA}", model, DEGER_TALIMAT,
                       json.dumps(parca, ensure_ascii=False), 16000, effort))
    return r

def degerlendirme_coz(sonuc):
    cikti = {}
    for r in sonuc.values():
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
    return cikti

def uretim_istekleri(Q, CATS, D1):
    r = []
    for kod, ad in CATS.items():
        if kod in ATLA or len(kod) > 1 and kod.isupper() or kod in ("ALL", "YORE", "KID"):
            continue
        if not any(q["p"] == kod for q in Q):
            continue
        adet = math.ceil(ADET_OZEL.get(kod, YENI_ADET) * FAZLA)
        mevcut = [q for q in Q if q["p"] == kod]
        iyi = [q for i, q in enumerate(Q) if q["p"] == kod and D1.get(i, {}).get("g") == 3 and not D1.get(i, {}).get("k")]
        ornek = "\n".join(f"- {q['q']} → {q['o'][0]}" for q in iyi[:12])
        kacin = "\n".join(q["q"][:110] for q in mevcut[:700])
        tarif = TARIF.get(kod, f"{ad} konusunda bilgi soruları.")
        sistem = ANAGRAM_TALIMAT if tarif == "ANAGRAM" else URET_TALIMAT
        parti = math.ceil(adet / PARCA_URET)
        for j in range(parti):
            n = min(PARCA_URET, adet - j * PARCA_URET)
            icerik = (f"Kategori: {ad}\n" + ("" if tarif == "ANAGRAM" else f"Tarif: {tarif}\n") +
                      f"{n} YENİ soru yaz. Bu, {parti} partiden {j + 1}. parti; diğer partiler aynı konuda "
                      f"başka sorular yazıyor, bu yüzden konunun farklı ve az işlenmiş alt alanlarından seç "
                      f"(parti {j + 1} için alfabetik olarak farklı başlıklardan başla).\n")
            if ornek:
                icerik += f"\nBeğendiğimiz mevcut sorulardan örnekler (tarz için):\n{ornek}\n"
            icerik += f"\nBunları tekrar etme (mevcut sorular):\n{kacin}"
            r.append(istek(f"uret-{kod}-{j}", MODEL_URET, sistem, icerik, 32000, "high"))
    return r

def uretim_coz(sonuc, Q):
    var_olan = {(norm(q["q"]), norm(q["o"][0])) for q in Q}
    var_soru = {norm(q["q"]) for q in Q}
    yeni, red = [], []
    for cid, r in sonuc.items():
        kod = cid.split("-")[1]
        if not r["ok"]:
            red.append((kod, "istek başarısız", r["metin"]))
            continue
        try:
            liste = json_ayikla(r["metin"])
        except (ValueError, json.JSONDecodeError):
            red.append((kod, "cevap çözümlenemedi", ""))
            continue
        for s in liste:
            if not isinstance(s, dict):
                continue
            o = s.get("o")
            if kod == "b":
                k = tr_upper(s.get("k", ""))
                if not (isinstance(o, list) and o and harfler(k) == harfler(o[0])) or norm(k) == norm(o[0]):
                    red.append((kod, "anagram harfleri tutmuyor", json.dumps(s, ensure_ascii=False)))
                    continue
                if any(isinstance(x, str) and harfler(x) == harfler(k) for x in o[1:]):
                    red.append((kod, "yanlış şık da anagram", json.dumps(s, ensure_ascii=False)))
                    continue
                q = f"🔤 {k}\nBu harflerle hangi kelime yazılır?"
                o = [tr_upper(x) for x in o]
            else:
                q = s.get("q")
            if not gecerli_soru(q, o):
                red.append((kod, "biçim hatalı", json.dumps(s, ensure_ascii=False)))
                continue
            if kod == "K" and len(q) > 125:
                red.append((kod, "125 karakterden uzun", q))
                continue
            if (norm(q), norm(o[0])) in var_olan or norm(q) in var_soru:
                red.append((kod, "zaten var", q))
                continue
            var_olan.add((norm(q), norm(o[0]))); var_soru.add(norm(q))
            yeni.append({"p": kod, "q": q.strip(), "o": [x.strip() for x in o], "e": str(s.get("e", "")).strip()})
    return yeni, red


# ================= uygulama =================
def etiket(soru, d):
    if d.get("z") in (1, 2, 3):
        soru["z"] = d["z"]
    if isinstance(d.get("c"), bool):
        soru["c"] = 1 if d["c"] else 0
    if d.get("g") in (1, 2, 3):
        soru["g"] = d["g"]
    if d.get("k") is True:
        soru["k"] = 1
    else:
        soru.pop("k", None)

def silinmeli(soru, d):
    if d.get("durum") == "hatali" and d.get("guven") == "yuksek":
        return "hatalı: " + str(d.get("not", ""))
    if d.get("k") is True:
        return "" if d.get("c") is not False else "bariz ve çocuğa uygun değil"
    if d.get("g") == 1:
        return "zayıf: " + str(d.get("not", ""))
    return ""

def guncel_html(yerel):
    try:
        with urllib.request.urlopen(GUNCEL_URL, timeout=30) as r:
            html = r.read().decode("utf-8")
        soru_satiri(html)
        print("  Sitenin en güncel index.html dosyası indirildi.")
        return html
    except Exception as e:
        print(f"  Uyarı: güncel dosya indirilemedi ({e}); yerel dosya kullanılıyor.")
        return yerel

def uygula(Q, html_yerel, D1, yeni, D3, red, CATS):
    os.makedirs(CIKTI, exist_ok=True)
    silinen, Q2 = [], []
    for i, s in enumerate(Q):
        d = D1.get(i)
        if d is None:
            Q2.append(s); continue
        neden = silinmeli(s, d)
        if neden:
            silinen.append([s["p"], neden, s["q"], s["o"][0]]); continue
        etiket(s, d); Q2.append(s)

    adaylar = {}
    for j, s in enumerate(yeni):
        d = D3.get(j)
        if d is None:
            red.append((s["p"], "kontrol sonucu yok", s["q"])); continue
        if d.get("durum") != "dogru" or d.get("guven") == "dusuk":
            red.append((s["p"], "kontrolden geçmedi: " + str(d.get("not", "")), s["q"])); continue
        if d.get("k") is True or d.get("g", 1) < 2:
            red.append((s["p"], "fazla kolay ya da zayıf: " + str(d.get("not", "")), s["q"])); continue
        etiket(s, d)
        adaylar.setdefault(s["p"], []).append(s)
    eklenen = []
    for kod, liste in adaylar.items():
        liste.sort(key=lambda s: (-s.get("g", 2), -s.get("z", 2)))
        hedef = ADET_OZEL.get(kod, YENI_ADET)
        eklenen += liste[:hedef]
        for s in liste[hedef:]:
            red.append((kod, "fazlalık (hedef doldu)", s["q"]))
    Q2 += eklenen

    html = guncel_html(html_yerel)
    m = soru_satiri(html)
    html = html[:m.start()] + "const Q=" + json.dumps(Q2, ensure_ascii=False, separators=(",", ":")) + ";" + html[m.end():]
    open(os.path.join(CIKTI, "index.html"), "w", encoding="utf-8").write(html)
    with open(os.path.join(CIKTI, "silinenler.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";"); w.writerow(["Kategori", "Neden", "Soru", "Doğru cevap"]); w.writerows(silinen)
    with open(os.path.join(CIKTI, "yeni_sorular.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";"); w.writerow(["Kategori", "Soru", "Doğru", "Yanlış 1", "Yanlış 2", "Yanlış 3", "Kalite", "Zorluk"])
        w.writerows([[s["p"], s["q"]] + s["o"] + [s.get("g"), s.get("z")] for s in eklenen])
    with open(os.path.join(CIKTI, "elenen_yeni.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";"); w.writerow(["Kategori", "Neden", "Ayrıntı"]); w.writerows(red)

    say = lambda L, f: sum(1 for s in L if f(s))
    satir = []
    for kod in sorted({s["p"] for s in Q2}, key=lambda k: -say(Q2, lambda s: s["p"] == k)):
        satir.append(f"| {kod} | {CATS.get(kod, kod)} | {say(Q2, lambda s: s['p'] == kod)} | "
                     f"{say(Q2, lambda s: s['p'] == kod and not s.get('k'))} | {say(eklenen, lambda s: s['p'] == kod)} |")
    rapor = f"""# Soru kalitesi raporu ({BUGUN})

| | |
|---|---|
| Önceki soru sayısı | {len(Q):,} |
| Yeni soru sayısı | {len(Q2):,} |
| Silinen (zayıf/hatalı) | {len(silinen):,} (silinenler.csv) |
| Çocuk düzeyi (k=1, yalnızca Çocuk modu) | {say(Q2, lambda s: s.get('k')):,} |
| Eklenen yeni soru | {len(eklenen):,} (yeni_sorular.csv) |
| Elenen yeni soru | {len(red):,} (elenen_yeni.csv) |
| Kalite | iyi {say(Q2, lambda s: s.get('g') == 3):,} · idare eder {say(Q2, lambda s: s.get('g') == 2):,} |

| Kod | Kategori | Toplam | Yetişkin (k=0) | Yeni |
|---|---|---|---|---|
""" + "\n".join(satir) + "\n"
    open(os.path.join(CIKTI, "rapor.md"), "w", encoding="utf-8").write(rapor)
    print("\n" + rapor)
    print(f"Bitti. '{CIKTI}' klasöründeki index.html ve rapor.md dosyalarını Claude'a gönderin.")


# ================= ana akış =================
def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if len(sys.argv) < 2:
        sys.exit("Kullanım: python kalite_araci.py index.html")
    html = open(sys.argv[1], encoding="utf-8").read()
    Q = json.loads(soru_satiri(html).group(1))
    CATS = kategoriler(html)
    os.makedirs(CALISMA, exist_ok=True)
    print(f"{len(Q):,} soru okundu.")
    client = istemci()

    # Tur 1: ayıklama
    r1 = degerlendirme_istekleri(list(enumerate(Q)), "a", MODEL_AYIKLA, "low")
    s1 = bekle_ve_al(client, gonder(client, r1, "tur1", MODEL_AYIKLA, len(Q) * 60 + len(r1) * 900,
                                    f"TUR 1/3 — AYIKLAMA: {len(Q):,} soru etiketlenecek"), "tur1")
    D1 = degerlendirme_coz(s1)
    print(f"  Tur 1: {len(D1):,} / {len(Q):,} soru değerlendirildi.")

    # Tur 2: üretim
    r2 = uretim_istekleri(Q, CATS, D1)
    toplam = sum(math.ceil(ADET_OZEL.get(k, YENI_ADET) * FAZLA) for k in CATS
                 if k not in ATLA and k not in ("ALL", "YORE", "KID") and any(q["p"] == k for q in Q))
    s2 = bekle_ve_al(client, gonder(client, r2, "tur2", MODEL_URET, toplam * 160 + len(r2) * 7000,
                                    f"TUR 2/3 — ÜRETİM: yaklaşık {toplam:,} yeni soru yazılacak"), "tur2")
    yeni, red = uretim_coz(s2, Q)
    kaydet("yeni_sorular.json", yeni)
    print(f"  Tur 2: {len(yeni):,} yeni soru üretildi ({len(red)} biçim/tekrar nedeniyle elendi).")

    # Tur 3: yeni soruların kontrolü
    r3 = degerlendirme_istekleri(list(enumerate(yeni)), "y", MODEL_KONTROL, "medium")
    s3 = bekle_ve_al(client, gonder(client, r3, "tur3", MODEL_KONTROL, len(yeni) * 60 + len(r3) * 2000,
                                    f"TUR 3/3 — KONTROL: {len(yeni):,} yeni soru denetlenecek"), "tur3")
    D3 = degerlendirme_coz(s3)

    uygula(Q, html, D1, yeni, D3, red, CATS)


if __name__ == "__main__":
    main()
