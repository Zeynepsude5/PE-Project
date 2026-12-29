// Model çıktısı sayfaya her zaman metin olarak yazılır (textContent), HTML olarak yorumlanmaz.
const bul = (id) => document.getElementById(id);

function oge(etiket, metin, sinif) {
  const o = document.createElement(etiket);
  if (metin !== undefined) o.textContent = metin;
  if (sinif) o.className = sinif;
  return o;
}

const DURUMLAR = {
  cevaplandi: "Yanıt",
  eksik_bilgi: "Birkaç bilgiye daha ihtiyaç var",
  kapsam_disi: "Bu soru kapsam dışında",
};
const HESAPLAR = {
  ihbar_suresi: "İhbar",
  yillik_izin: "Yıllık izin",
  fazla_mesai: "Fazla mesai ücreti",
  kidem_tazminati: "Kıdem tazminatı (tahmini)",
};
const tl = (n) => n.toLocaleString("tr-TR", { minimumFractionDigits: 2 }) + " TL";
const DEGERLER = {
  ihbar_suresi_hafta: (n) => `${n} hafta`,
  ihbar_tazminati_tl: tl,
  yillik_izin_gun: (n) => `${n} gün`,
  fazla_mesai_ucreti_tl: tl,
  kidem_tazminati_tl: tl,
};

let sonSoru = "";
let sayac;

const maddeAdi = (m) => `${m.kanun} sayılı Kanun madde ${m.madde}: ${m.baslik}`;

function mesgul(acik) {
  document.querySelectorAll("button[type=submit], .ornekler button")
    .forEach((d) => { d.disabled = acik; });
  bul("bekleme").hidden = !acik;
  clearInterval(sayac);
  if (!acik) return;
  let saniye = 0;
  const yaz = () => {
    bul("bekleme").textContent = saniye < 15
      ? `Yanıt hazırlanıyor (${saniye} sn)`
      : `Servis yoğun, yanıt bekleniyor (${saniye} sn)`;
    saniye += 1;
  };
  yaz();
  sayac = setInterval(yaz, 1000);
}

function hesaplariGoster(hesaplar) {
  bul("hesap").hidden = !hesaplar.length;
  bul("hesap-kartlari").replaceChildren(...hesaplar.map((h) => {
    const kart = oge("div", undefined, "kart");
    kart.append(oge("p", HESAPLAR[h.ad]));
    const degerler = Object.entries(h.sonuc).filter(([ad]) => DEGERLER[ad])
      .map(([ad, deger]) => DEGERLER[ad](deger));
    kart.append(oge("p", degerler.join(", "), "tutar"), oge("p", h.hesap),
      oge("p", h.uyari, "uyari"));
    return kart;
  }));
}

function dayanaklariGoster(maddeler) {
  bul("dayanak").hidden = !maddeler.length;
  bul("dayanak-listesi").replaceChildren(...maddeler.map((m) => {
    const d = oge("details");
    d.append(oge("summary", maddeAdi(m)), oge("p", m.metin, "metin"));
    if (/^https:\/\//.test(m.kaynak)) {
      const a = oge("a", "Resmî metin (mevzuat.gov.tr)", "kaynak");
      a.href = m.kaynak;
      a.target = "_blank";
      a.rel = "noopener";
      d.append(a);
    }
    return d;
  }));
}

function eksikleriGoster(s) {
  const goster = s.durum === "eksik_bilgi" && s.eksik_bilgiler.length > 0;
  bul("eksik").hidden = !goster;
  bul("eksik-alanlar").replaceChildren(...(goster ? s.eksik_bilgiler : []).map((ad, i) => {
    const kutu = oge("div");
    const etiket = oge("label", ad.charAt(0).toLocaleUpperCase("tr") + ad.slice(1));
    const girdi = oge("input");
    etiket.htmlFor = girdi.id = `eksik-${i}`;
    girdi.name = ad;
    girdi.maxLength = 100;
    girdi.required = true;
    kutu.append(etiket, girdi);
    return kutu;
  }));
}

function adimlariGoster(s, surum) {
  const adimlar = [];
  const ekle = (baslik, satirlar = []) => {
    const li = oge("li", baslik);
    if (satirlar.length) {
      const ul = oge("ul");
      ul.append(...satirlar.map((x) => oge("li", x)));
      li.append(ul);
    }
    adimlar.push(li);
  };
  if (s.cozumleme) {
    ekle("Çözümleme: soru kapsam, konu ve bilgilere ayrıldı.", [
      ...s.cozumleme.bilgiler,
      ...s.cozumleme.eksik_bilgiler.map((e) => `Eksik: ${e}`),
    ]);
  }
  if (s.maddeler.length) {
    ekle("RAG: soruya en yakın kanun maddeleri bulundu.",
      s.maddeler.map((m) => `${maddeAdi(m)} (benzerlik ${m.puan.toLocaleString("tr-TR")})`));
  }
  if (s.araclar.length) {
    ekle("Araç çağrısı: hesabı kod yaptı.", s.araclar.map((a) =>
      `${a.ad}(${Object.entries(a.girdiler).map(([k, v]) => `${k}=${v}`).join(", ")})`
      + (a.cikti.hata ? ` reddedildi: ${a.cikti.hata}` : "")));
  }
  if (s.taslak) {
    ekle(s.sorunlar.length ? "Denetim: taslakta sorun bulundu ve yanıt düzeltildi."
      : "Denetim: taslak kaynakla karşılaştırıldı, sorun bulunmadı.", s.sorunlar);
  }
  if (!adimlar.length) ekle("Yanıt tek istekte, kanun metni verilmeden üretildi.");
  bul("adim-listesi").replaceChildren(...adimlar);
  bul("olcum").textContent = `Prompt sürümü ${surum.toUpperCase()}, ${s.istek_sayisi} model isteği, `
    + `${(s.girdi_token + s.cikti_token).toLocaleString("tr-TR")} token, `
    + `${s.sure_sn.toLocaleString("tr-TR")} saniye.`;
}

async function sor(soru) {
  sonSoru = soru;
  const surum = bul("surum").value;
  bul("hata").hidden = true;
  bul("sonuc").hidden = true;
  mesgul(true);
  try {
    const yanit = await fetch("/api/sor", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ soru, surum }),
    });
    const s = await yanit.json().catch(() => ({}));
    if (!yanit.ok) {
      throw new Error(s.hata || (yanit.status === 422
        ? "Soru 3 ile 1000 karakter arasında olmalı." : "Beklenmeyen bir hata oluştu."));
    }
    bul("durum").textContent = DURUMLAR[s.durum] || "Yanıt";
    bul("yanit").textContent = s.yanit.replaceAll("**", "");  // V1 Markdown üretebiliyor
    eksikleriGoster(s);
    hesaplariGoster(s.hesaplar);
    dayanaklariGoster(s.dayanak);
    adimlariGoster(s, surum);
    bul("sonuc").hidden = false;
    bul("ornekler").hidden = true;
    bul("sonuc").focus({ preventScroll: true });
    bul("sonuc").scrollIntoView({ block: "nearest" });
  } catch (hata) {
    bul("hata").textContent = hata instanceof TypeError
      ? "Sunucuya ulaşılamadı. Bağlantınızı kontrol edip tekrar deneyin." : hata.message;
    bul("hata").hidden = false;
  } finally {
    mesgul(false);
  }
}

bul("form").addEventListener("submit", (olay) => {
  olay.preventDefault();
  sor(bul("soru").value.trim());
});

document.querySelectorAll(".ornekler button").forEach((dugme) => {
  dugme.addEventListener("click", () => {
    bul("soru").value = dugme.textContent;
    sor(dugme.textContent);
  });
});

// Eksik bilgiler ilk sorunun sonuna eklenir ve soru yeniden gönderilir.
bul("eksik").addEventListener("submit", (olay) => {
  olay.preventDefault();
  const ekler = [...new FormData(olay.target)].map(([ad, deger]) => `${ad}: ${deger.trim()}`);
  const soru = `${sonSoru} Ek bilgi: ${ekler.join(", ")}.`;
  bul("soru").value = soru;
  sor(soru);
});
