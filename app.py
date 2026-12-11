import json
import os
import random
from flask import Flask, jsonify, render_template, request, send_from_directory, session

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "degistirilmesi-gereken-gizli-anahtar")

MAX_YANLIS = 3
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SORULAR_DOSYASI = os.path.join(BASE_DIR, "sorular.json")


def sorulari_yukle():
    if not os.path.exists(SORULAR_DOSYASI):
        return []
    with open(SORULAR_DOSYASI, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def yeni_oyun_baslat():
    sorular = sorulari_yukle()
    karisik_indeksler = list(range(len(sorular)))
    random.shuffle(karisik_indeksler)

    session["soru_sirasi"] = karisik_indeksler
    session["mevcut_sira"] = 0
    session["yanlis_sayisi"] = 0
    session["kalan_hak"] = MAX_YANLIS
    session["puan"] = 0
    session["elendi"] = False
    session["oyun_bitti"] = False


def aktif_soruyu_al():
    sorular = sorulari_yukle()
    sira = session.get("soru_sirasi", [])
    idx = session.get("mevcut_sira", 0)

    if not sorular or idx >= len(sira):
        return None

    soru = sorular[sira[idx]]
    return {
        "index": idx,
        "toplam": len(sira),
        "soru": soru.get("soru", ""),
        "secenekler": soru.get("secenekler", []),
    }


@app.route("/")
def ana_sayfa():
    if "kalan_hak" not in session:
        yeni_oyun_baslat()

    return render_template(
        "index.html",
        kalan_hak=session.get("kalan_hak", MAX_YANLIS),
        yanlis_sayisi=session.get("yanlis_sayisi", 0),
        puan=session.get("puan", 0),
        elendi=session.get("elendi", False),
        oyun_bitti=session.get("oyun_bitti", False),
        soru=aktif_soruyu_al(),
    )


@app.route("/yeniden-baslat", methods=["POST", "GET"])
def yeniden_baslat():
    yeni_oyun_baslat()
    return jsonify({
        "durum": "basladi",
        "kalan_hak": session["kalan_hak"],
        "yanlis_sayisi": session["yanlis_sayisi"],
        "puan": session["puan"],
        "elendi": session["elendi"],
        "oyun_bitti": session["oyun_bitti"],
        "soru": aktif_soruyu_al(),
    })


@app.route("/cevapla", methods=["POST"])
def cevapla():
    if session.get("elendi") or session.get("oyun_bitti"):
        return jsonify({
            "dogru": False,
            "elendi": session.get("elendi", False),
            "oyun_bitti": session.get("oyun_bitti", False),
            "kalan_hak": session.get("kalan_hak", 0),
            "yanlis_sayisi": session.get("yanlis_sayisi", MAX_YANLIS),
            "puan": session.get("puan", 0),
            "mesaj": "3 yanlış yaptın, elendin!" if session.get("elendi") else "Oyun tamamlandı!",
            "soru": None,
        })

    veri = request.get_json(silent=True) or request.form
    secilen_cevap = veri.get("cevap", "")

    sorular = sorulari_yukle()
    sira = session.get("soru_sirasi", [])
    idx = session.get("mevcut_sira", 0)

    if not sorular or idx >= len(sira):
        session["oyun_bitti"] = True
        return jsonify({
            "dogru": False,
            "elendi": False,
            "oyun_bitti": True,
            "kalan_hak": session.get("kalan_hak", MAX_YANLIS),
            "yanlis_sayisi": session.get("yanlis_sayisi", 0),
            "puan": session.get("puan", 0),
            "mesaj": "Tüm soruları tamamladın!",
            "soru": None,
        })

    aktif_soru_obj = sorular[sira[idx]]
    dogru_cevap = aktif_soru_obj.get("cevap", "")
    dogru_mu = secilen_cevap == dogru_cevap

    if dogru_mu:
        session["puan"] = session.get("puan", 0) + 10
        session["mevcut_sira"] = idx + 1
    else:
        yeni_yanlis = session.get("yanlis_sayisi", 0) + 1
        kalan_hak = max(0, MAX_YANLIS - yeni_yanlis)
        session["yanlis_sayisi"] = yeni_yanlis
        session["kalan_hak"] = kalan_hak

        if yeni_yanlis >= MAX_YANLIS:
            session["elendi"] = True
            return jsonify({
                "dogru": False,
                "dogru_cevap": dogru_cevap,
                "elendi": True,
                "oyun_bitti": True,
                "kalan_hak": 0,
                "yanlis_sayisi": yeni_yanlis,
                "puan": session.get("puan", 0),
                "mesaj": "3 yanlış yaptın, elendin!",
                "soru": None,
            })

        session["mevcut_sira"] = idx + 1

    sonraki = aktif_soruyu_al()
    if sonraki is None:
        session["oyun_bitti"] = True

    return jsonify({
        "dogru": dogru_mu,
        "dogru_cevap": dogru_cevap,
        "elendi": session.get("elendi", False),
        "oyun_bitti": session.get("oyun_bitti", False),
        "kalan_hak": session.get("kalan_hak", MAX_YANLIS),
        "yanlis_sayisi": session.get("yanlis_sayisi", 0),
        "puan": session.get("puan", 0),
        "mesaj": "Doğru!" if dogru_mu else f"Yanlış! Kalan hakkın: {session.get('kalan_hak', 0)}",
        "soru": sonraki,
    })


@app.route("/manifest.json")
def manifest():
    return send_from_directory(BASE_DIR, "manifest.json", mimetype="application/manifest+json")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)