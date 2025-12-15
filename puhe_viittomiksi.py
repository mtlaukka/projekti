# puhe_viittomiksi.py
#
# - Kuuntelee puhetta taustasäikeessä
# - Muuttaa puheen tekstiksi (Google Speech Recognition)
# - Lemmatoi Stanzalla
# - Mapittaa lemman TUKIVIITTOMAT-sanakirjaan
# - Laittaa jonoon (lemma, image_path) Pygame-UI:lle
# - Kirjaa puuttuvat sanat loki.txt-tiedostoon (vain kerran / sana)

import os
import queue
import threading
import time
from typing import List

import speech_recognition as sr
import stanza

# KONFIGURAATIO

LANGUAGE_CODE = "fi-FI"
MISSING_LOG_PATH = "loki.txt"


TUKIVIITTOMAT = {
   
    
   
   "aamu": "viittomat/aamu.gif",
   "istua": "viittomat/istua.gif",
   "ilta": "viittomat/ilta.gif",
   "joulu": "viittomat/joulu.gif",
    "juoda": "viittomat/juoda.gif",
    "kissa": "viittomat/kissa.gif",
    "koira": "viittomat/koira.gif",
    "leipä": "viittomat/leipä.gif",
    "istua": "viittomat/istua.gif",
    "päivä": "viittomat/Päivä.gif",
    "siivota": "viittomat/siivota.gif",
    "sininen": "viittomat/sininen.gif",
    "syödä": "viittomat/syödä.gif",
    "tonttu": "viittomat/tonttu.gif",
    "vihreä": "viittomat/vihreä.gif",
    "yö": "viittomat/yö.gif",
    
}

# Jono Pygame-näytölle 
image_data_queue: "queue.Queue[tuple[str, str | None]]" = queue.Queue()

# PUUTTUVAT SANAT LOKI.TXT

def log_missing_word(lemma: str):
    """
    Kirjoittaa puuttuvan sanan lokiin *vain kerran*.
    Ei duplikaatteja.
    """
    lemma = lemma.strip().lower()
    if not lemma:
        return

    # jos lokia ei ole -> luodaan ja kirjoitetaan sana
    if not os.path.exists(MISSING_LOG_PATH):
        with open(MISSING_LOG_PATH, "w", encoding="utf-8") as f:
            f.write(lemma + "\n")
        print(f"[LOKI] Lisätty uusi puuttuva sana: {lemma}")
        return

    # luetaan nykyiset sanat
    with open(MISSING_LOG_PATH, "r", encoding="utf-8") as f:
        existing = {line.strip().lower() for line in f.readlines()}

    if lemma not in existing:
        with open(MISSING_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(lemma + "\n")
        print(f"[LOKI] Lisätty uusi puuttuva sana: {lemma}")
    else:
        # ei lisätä duplikaattia
        pass


# STANZA-PIPELINE

print("[NLP] Ladataan Stanza-suomi-malli (tokenize+lemma)...")
stanza.download("fi", processors="tokenize,lemma", verbose=False)
nlp = stanza.Pipeline(
    "fi",
    processors="tokenize,lemma",
    use_gpu=False,
    tokenize_no_ssplit=True,
    verbose=False,
)
print("[NLP] Stanza valmis.")


def lemmatize_finnish(text: str) -> List[str]:
    """Palauttaa listan lemmoja annetusta suomenkielisestä tekstistä."""
    if not text.strip():
        return []

    doc = nlp(text)
    lemmas: List[str] = []
    for sent in doc.sentences:
        for word in sent.words:
            lemma = word.lemma.lower().strip()
            if lemma:
                lemmas.append(lemma)
    return lemmas


# PUHEENTUNNISTUS

def recognize_speech(recognizer: sr.Recognizer, source: sr.Microphone) -> str | None:
    """
    Kuuntelee yhden puhepätkän ja palauttaa tekstin.
    Palauttaa None, jos virhe / ei puhetta.
    """
    try:
        print("[STT] Kuunnellaan...")
        audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)
        print("[STT] Tunnistetaan...")
        text = recognizer.recognize_google(audio, language=LANGUAGE_CODE)
        print(f"[STT] Tunnistettu: {text}")
        return text
    except sr.WaitTimeoutError:
        print("[STT] Ei puhetta (timeout).")
        return None
    except sr.UnknownValueError:
        print("[STT] Puhetta ei saatu tulkittua.")
        return None
    except sr.RequestError as e:
        print(f"[STT] Virhe Google STT -pyynnössä: {e}")
        return None
    except Exception as e:
        print(f"[STT] Odottamaton virhe: {e}")
        return None


def handle_text(text: str):
    """
    Saa tunnistetun tekstin,
    lemmat ja puskee jonoon (lemma, image_path).
    Jos viittomaa ei löydy, kirjataan lemma lokiin.
    """
    if not text:
        return

    lemmas = lemmatize_finnish(text)
    print(f"[NLP] Lemmat: {lemmas}")

    for lemma in lemmas:
        path = TUKIVIITTOMAT.get(lemma)
        if path:
            print(f"[MAP] Löytyi viittoma sanalle '{lemma}': {path}")
            image_data_queue.put((lemma, path))
        else:
            print(f"[MAP] Ei viittomaa sanalle '{lemma}' – kirjataan lokiin.")
            log_missing_word(lemma)


def kuuntele_jatkuvasti():
    """
    Taustasäie: kalibroi melun ja kuuntelee puhetta loopissa.
    Jos teksti tunnistuu, se lemmatoidaan ja lemmoille haetaan viittomat.
    """
    recognizer = sr.Recognizer()

    with sr.Microphone() as source:
        print("[STT] Kalibroidaan taustamelu, odota hetki...")
        recognizer.adjust_for_ambient_noise(source, duration=1.5)
        print("[STT] Valmis – kuuntelen jatkuvasti (CTRL+C sulkee).")

        while True:
            text = recognize_speech(recognizer, source)
            if text:
                handle_text(text)
            # pieni tauko, ettei ylivuotoa
            time.sleep(0.2)



if __name__ == "__main__":
    t = threading.Thread(target=kuuntele_jatkuvasti, daemon=False)
    t.start()
    t.join()

