# -*- coding: utf-8 -*-
"""
Reproduktiv yoshdagi erkaklarda varikotseleni minimal invaziv texnologiyalar
asosida davolashni takomillashtirish — klinik qaror qo'llab-quvvatlash dasturi.

DGU asosidagi boshlang'ich skelet.
Ishga tushirish:
    pip install streamlit pandas
    streamlit run app.py
"""

import sqlite3
from datetime import datetime
import pandas as pd
import streamlit as st

DB = "varikotsele.db"


# ---------------------------------------------------------------------------
# 1. MA'LUMOTLAR BAZASI
# ---------------------------------------------------------------------------
def init_db():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS bemorlar (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            sana            TEXT,
            fio             TEXT,
            yosh            INTEGER,
            tomon           TEXT,   -- chap / o'ng / ikki tomonlama
            daraja          TEXT,   -- I / II / III  (Dubin tasnifi)
            vena_diametri   REAL,   -- mm (USDG)
            reflux          TEXT,   -- bor / yo'q
            ogriq           TEXT,   -- bor / yo'q
            oldin_operatsiya TEXT,  -- ha / yo'q (retsidiv)
            sperm_konts     REAL,   -- mln/ml
            sperm_harakat   REAL,   -- %
            sperm_morf      REAL,   -- %
            testosteron     REAL,
            fsh             REAL,
            lh              REAL,
            tavsiya         TEXT,
            izoh            TEXT
        )
    """)
    # Davolashdan keyingi kuzatuv (monitoring) jadvali
    c.execute("""
        CREATE TABLE IF NOT EXISTS kuzatuv (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            bemor_id        INTEGER,
            sana            TEXT,
            oy              INTEGER,   -- operatsiyadan keyin nechanchi oy
            usul            TEXT,      -- qo'llanilgan minimal invaziv usul
            sperm_konts     REAL,
            sperm_harakat   REAL,
            asorat          TEXT,      -- gidrosele / retsidiv / yo'q ...
            homiladorlik    TEXT,      -- ha / yo'q
            izoh            TEXT,
            FOREIGN KEY (bemor_id) REFERENCES bemorlar(id)
        )
    """)
    conn.commit()
    conn.close()


def qoshish(data: dict):
    conn = sqlite3.connect(DB)
    cols = ",".join(data.keys())
    qs = ",".join(["?"] * len(data))
    conn.execute(f"INSERT INTO bemorlar ({cols}) VALUES ({qs})", tuple(data.values()))
    conn.commit()
    conn.close()


def kuzatuv_qoshish(data: dict):
    conn = sqlite3.connect(DB)
    cols = ",".join(data.keys())
    qs = ",".join(["?"] * len(data))
    conn.execute(f"INSERT INTO kuzatuv ({cols}) VALUES ({qs})", tuple(data.values()))
    conn.commit()
    conn.close()


def hammasi(jadval="bemorlar") -> pd.DataFrame:
    conn = sqlite3.connect(DB)
    df = pd.read_sql_query(f"SELECT * FROM {jadval} ORDER BY id DESC", conn)
    conn.close()
    return df


# ---------------------------------------------------------------------------
# 2. DAVOLASH USULINI TANLASH ALGORITMI
#    ====================================================================
#    DIQQAT: Bu NAMUNA mantiq. Aniq mezonlarni (qaysi ko'rsatkichda qaysi
#    usul) o'z dissertatsiyangiz / ilmiy rahbaringiz tasdiqlagan klinik
#    protokol asosida ALMASHTIRING. Dasturning ilmiy qiymati shu yerda.
#    ====================================================================
# ---------------------------------------------------------------------------
def tavsiya_berish(daraja, tomon, ogriq, oldin_operatsiya,
                   sperm_konts, sperm_harakat):
    # Spermogramma me'yorlari (WHO 2021 — namuna qiymatlar)
    patologik_sperma = (sperm_konts < 16) or (sperm_harakat < 42)
    simptomatik = (ogriq == "bor")

    # 1) Ko'rsatma bormi?
    if daraja == "I" and not patologik_sperma and not simptomatik:
        return ("Konservativ kuzatuv",
                "I daraja, simptomsiz, spermogramma me'yorida — dinamik kuzatuv tavsiya etiladi.")

    # 2) Retsidiv (oldin operatsiya bo'lgan) → endovaskulyar usul
    if oldin_operatsiya == "ha":
        return ("Perkutan emboliyalash / skleroterapiya",
                "Operatsiyadan keyingi retsidivda endovaskulyar usul afzal.")

    # 3) Ikki tomonlama yoki yuqori daraja → mikroxirurgik (gold standard)
    if tomon == "ikki tomonlama" or daraja in ("II", "III"):
        return ("Mikroxirurgik subinguinal varikotselektomiya (Marmar usuli)",
                "Eng past retsidiv va asorat darajasi; reproduktiv natijaga ijobiy ta'sir.")

    # 4) Standart variant
    return ("Mikroxirurgik subinguinal varikotselektomiya (Marmar usuli)",
            "Standart minimal invaziv tavsiya.")


# ---------------------------------------------------------------------------
# 3. INTERFEYS
# ---------------------------------------------------------------------------
def main():
    st.set_page_config(page_title="Varikotsele — qaror tizimi", layout="wide")
    init_db()

    st.title("🩺 Varikotseleni minimal invaziv davolash — qaror qo'llab-quvvatlash tizimi")
    st.caption("Reproduktiv yoshdagi erkaklar uchun klinik dastur")

    bolim = st.sidebar.radio(
        "Bo'lim",
        ["➕ Yangi bemor", "📋 Bemorlar ro'yxati", "📈 Kuzatuv (monitoring)", "📊 Statistika"]
    )

    # ----- YANGI BEMOR --------------------------------------------------
    if bolim == "➕ Yangi bemor":
        st.subheader("Yangi bemor ma'lumotlari")
        c1, c2, c3 = st.columns(3)
        with c1:
            fio = st.text_input("F.I.O.")
            yosh = st.number_input("Yosh", 15, 70, 30)
            tomon = st.selectbox("Tomoni", ["chap", "o'ng", "ikki tomonlama"])
            daraja = st.selectbox("Darajasi (Dubin)", ["I", "II", "III"])
        with c2:
            vena = st.number_input("Vena diametri (mm, USDG)", 0.0, 10.0, 3.0, 0.1)
            reflux = st.selectbox("Reflux", ["bor", "yo'q"])
            ogriq = st.selectbox("Og'riq / simptom", ["yo'q", "bor"])
            oldin = st.selectbox("Oldin operatsiya bo'lganmi?", ["yo'q", "ha"])
        with c3:
            konts = st.number_input("Spermatozoid konsentratsiyasi (mln/ml)", 0.0, 300.0, 20.0)
            harakat = st.number_input("Harakatchanlik (%)", 0.0, 100.0, 45.0)
            morf = st.number_input("Normal morfologiya (%)", 0.0, 100.0, 5.0)

        c4, c5, c6 = st.columns(3)
        testo = c4.number_input("Testosteron (nmol/l)", 0.0, 50.0, 15.0)
        fsh = c5.number_input("FSH (mIU/ml)", 0.0, 50.0, 5.0)
        lh = c6.number_input("LH (mIU/ml)", 0.0, 50.0, 5.0)
        izoh = st.text_area("Izoh")

        if st.button("Tavsiya olish va saqlash", type="primary"):
            tavsiya, sabab = tavsiya_berish(daraja, tomon, ogriq, oldin, konts, harakat)
            st.success(f"**Tavsiya etilgan usul:** {tavsiya}")
            st.info(f"Asos: {sabab}")
            qoshish({
                "sana": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "fio": fio, "yosh": yosh, "tomon": tomon, "daraja": daraja,
                "vena_diametri": vena, "reflux": reflux, "ogriq": ogriq,
                "oldin_operatsiya": oldin, "sperm_konts": konts,
                "sperm_harakat": harakat, "sperm_morf": morf,
                "testosteron": testo, "fsh": fsh, "lh": lh,
                "tavsiya": tavsiya, "izoh": izoh,
            })
            st.toast("Bemor saqlandi ✅")

    # ----- BEMORLAR RO'YXATI --------------------------------------------
    elif bolim == "📋 Bemorlar ro'yxati":
        st.subheader("Saqlangan bemorlar")
        df = hammasi("bemorlar")
        if df.empty:
            st.warning("Hozircha bemor yo'q.")
        else:
            st.dataframe(df, use_container_width=True)
            st.download_button("⬇️ Excelga (CSV) yuklab olish",
                               df.to_csv(index=False).encode("utf-8-sig"),
                               "bemorlar.csv", "text/csv")

    # ----- KUZATUV ------------------------------------------------------
    elif bolim == "📈 Kuzatuv (monitoring)":
        st.subheader("Davolashdan keyingi kuzatuv")
        bemorlar = hammasi("bemorlar")
        if bemorlar.empty:
            st.warning("Avval bemor qo'shing.")
        else:
            tanlov = st.selectbox(
                "Bemor",
                bemorlar["id"].tolist(),
                format_func=lambda i: f"#{i} — {bemorlar.loc[bemorlar.id==i,'fio'].values[0]}"
            )
            c1, c2, c3 = st.columns(3)
            oy = c1.number_input("Operatsiyadan keyin (oy)", 1, 36, 3)
            usul = c2.text_input("Qo'llanilgan usul")
            asorat = c3.selectbox("Asorat", ["yo'q", "gidrosele", "retsidiv", "boshqa"])
            k_konts = c1.number_input("Sperma konsentratsiyasi (mln/ml)", 0.0, 300.0, 25.0, key="kk")
            k_harakat = c2.number_input("Harakatchanlik (%)", 0.0, 100.0, 50.0, key="kh")
            homila = c3.selectbox("Homiladorlik", ["yo'q", "ha"])
            if st.button("Kuzatuvni saqlash", type="primary"):
                kuzatuv_qoshish({
                    "bemor_id": int(tanlov),
                    "sana": datetime.now().strftime("%Y-%m-%d"),
                    "oy": oy, "usul": usul, "sperm_konts": k_konts,
                    "sperm_harakat": k_harakat, "asorat": asorat,
                    "homiladorlik": homila, "izoh": "",
                })
                st.toast("Kuzatuv saqlandi ✅")
            st.divider()
            st.dataframe(hammasi("kuzatuv"), use_container_width=True)

    # ----- STATISTIKA ---------------------------------------------------
    elif bolim == "📊 Statistika":
        st.subheader("Umumiy statistika")
        df = hammasi("bemorlar")
        if df.empty:
            st.warning("Ma'lumot yo'q.")
        else:
            c1, c2, c3 = st.columns(3)
            c1.metric("Jami bemorlar", len(df))
            c2.metric("O'rtacha yosh", round(df["yosh"].mean(), 1))
            c3.metric("Ikki tomonlama", int((df["tomon"] == "ikki tomonlama").sum()))
            st.write("**Tavsiya etilgan usullar taqsimoti:**")
            st.bar_chart(df["tavsiya"].value_counts())
            st.write("**Daraja bo'yicha:**")
            st.bar_chart(df["daraja"].value_counts())


if __name__ == "__main__":
    main()
