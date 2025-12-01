
# Asetukset, Stanza-alustus, Lematisaatio, Kuuntelusäie-logiikka

import queue
import os
import speech_recognition as sr
import time
import stanza # <-- UUSI: Lematisaatiota varten
import sys
import threading


# Pygame-näytön asetukset 
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600
IMAGE_DURATION = 2.0  # Kuvan näyttöaika


image_data_queue = queue.Queue()

# Sanasto
TUKIVIITTOMAT = {

    "sinä": "viittomat/sina.png",
    "syö": "viittomat/syo.png",
    "juo": "viittomat/juo.png",
    "apu": "viittomat/apu.png",
    "äiti": "viittomat/äiti.png", 
    "perhe": "viittomat/perhe.png",
}

# STAZNA
try:
    print("Ladataan ja alustetaan Stanza-pipeline (lematisaattori)...")
    # Alustetaan Stanza 
    nlp = stanza.Pipeline(lang='fi', processors='tokenize,mwt,pos,lemma', verbose=False, package='ftb') 
  
except Exception as e:
    print(f"FATAL: Stanza-mallin lataus epäonnistui: {e}")
    sys.exit(1)


# LEMATISAATIO 

def lematisaatio(teksti):
    """Muuntaa tekstin listaksi perusmuotoja (lemmat)."""
    if not teksti: return []
    try:
        doc = nlp(teksti)
        perusmuodot = []
        for sent in doc.sentences:
            for word in sent.words:
                # Erotetaan lemma, jos siinä on ylimääräistä tietoa (esim. "sana#numero")
                puhdas_lemma = word.lemma.split('#')[0]
                if puhdas_lemma.isalpha(): 
                    perusmuodot.append(puhdas_lemma.lower())
        return perusmuodot
    except Exception as e:
        print(f"Stanza-lematisaatiovirhe: {e}")
        return []

# PUHEENTUNNISTUS

def kuuntele_jatkuvasti():
    """Jatkuva puheentunnistussilmukka, joka pyörii omassa säikeessään."""
    
    r = sr.Recognizer()
    
    try:
        mic = sr.Microphone()
    except Exception as e:
        print(f"!!! VIRHE: Mikrofonin alustus epäonnistui: {e}")
        return # Lopetetaan säie virheen sattuessa
        
    print("\n[KUUNTELUSÄIE] Aloitettu kuuntelu. Puhu mikrofoniin...")

    while True:
        try:
            with mic as source:
                r.adjust_for_ambient_noise(source)
                print("[KUUNTELUSÄIE] Odotan puhetta...")
                
                audio = r.listen(source)
                
            print("[KUUNTELUSÄIE] Tunnistetaan puhetta...")
            
            # 1. Tunnistus
            teksti = r.recognize_google(audio, language="fi-FI") 
            print(f"[KUUNTELUSÄIE] Tunnistettu teksti: '{teksti}'")
            
            # 2. Lematisaatio 
            lemmat = lematisaatio(teksti)
            print(f"[KUUNTELUSÄIE] Tunnistetut perusmuodot: {lemmat}")
            
            # 3. Etsi vastaavia viittomia perusmuodoista ja laita ne jonoon
            for lemma in lemmat:
                if lemma in TUKIVIITTOMAT:
                    polku = TUKIVIITTOMAT[lemma]
                    
                    if os.path.exists(polku):
                        print(f"[KUUNTELUSÄIE] Löydetty viittoma sanalle '{lemma}'. Lisätään jonoon.")
                        image_data_queue.put((lemma, polku))
                    else:
                        print(f"!!! VIRHE: Viittomakuvaa ei löydy polusta '{polku}'. Tarkista tiedostonimi.")
                # Sanaa ei tarvitse erikseen tulostaa, jos sitä ei löydy sanastosta.
            
        except sr.UnknownValueError:
            pass # Ei saatu selvää puheesta
        except sr.RequestError as e:
            print(f"[KUUNTELUSÄIE] Virhe Googlen puheentunnistuspalvelussa; {e}")
        except Exception as e:
            print(f"[KUUNTELUSÄIE] Yleinen virhe kuuntelussa: {e}")
            time.sleep(1)

