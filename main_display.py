
# Pygame-käyttöliittymän, kuvanäytön ja langan hallinnan

import pygame
import time
import threading
import sys
from PIL import Image 
import queue 

# TUO PUHEENTUNNISTUSLOGIIKASTA

from puhe_viittomiksi import (
    kuuntele_jatkuvasti,    # Funktio käynnistettäväksi omassa säikeessään
    image_data_queue,       # Jono, jota käytetään tiedon siirtoon
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    IMAGE_DURATION,
    TUKIVIITTOMAT           # Sanasto
)

# --- PYGAME PÄÄSILMUKKA ---

def nayta_viittomat():
    """Pygame-ikkunan ja näyttölogiikan käsittely päsäikeessä."""
    
    font_size = 40
    
    try:
        pygame.init()
        
        # Fontti
        try:
            font = pygame.font.SysFont('Arial', font_size, bold=True)
        except:
            font = pygame.font.Font(None, font_size)

        screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Tukiviittomat - Kuuntelen...")
        clock = pygame.time.Clock()
        
        # 1. Aloitetaan kuuntelusäie
        listening_thread = threading.Thread(target=kuuntele_jatkuvasti, daemon=True)
        listening_thread.start()
        
        running = True
        current_image_data = None 
        display_end_time = 0
        
        print("\n--- PÄÄSÄIE (PYGAME) KÄYNNISTETTY ---")

        while running:
            # Tapahtumien käsittely 
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
            
            current_time = time.time()
            
            # 2. Tarkista jono: Otetaan kuva jonosta vain, jos edellinen näyttöaika on kulunut
            if current_time > display_end_time:
                try:
                    # Jos jono ei ole tyhjä, ota uusi data
                    current_lemma, current_path = image_data_queue.get(block=False) 
                except queue.Empty:
                    # Jono oli tyhjä
                    pass
                else:
                    # Uusi data saatu
                    try:
                        # Kuvan lataus ja valmistelu 
                        pil_image = Image.open(current_path).convert("RGBA")
                        
                        pygame_image = pygame.image.frombuffer(
                            pil_image.tobytes(), 
                            pil_image.size, 
                            pil_image.mode
                        )
                        
                        # Skaalaa kuva
                        scaled_image = pygame.transform.scale(pygame_image, (400, 300))
                        
                        current_image_data = (current_lemma, scaled_image)
                        display_end_time = current_time + IMAGE_DURATION
                        
                        print(f"[PYGAME] Näytetään: {current_lemma}")

                    except Exception as e:
                        print(f"[PYGAME] Virhe kuvan latauksessa/muunnoksessa: {e}. Polku: {current_path}")
                        current_image_data = None 
            
            # 3. Piirrä näyttö
            screen.fill((255, 255, 255)) # Valkoinen
            
            if current_image_data:
                lemma, image_surface = current_image_data
                
                # Piirrä kuva
                x_pos = (SCREEN_WIDTH - image_surface.get_width()) // 2
                y_pos = (SCREEN_HEIGHT - image_surface.get_height()) // 2
                screen.blit(image_surface, (x_pos, y_pos - 50)) 

                # Teksti 
                text_surface = font.render(lemma.upper(), True, (0, 0, 0))
                text_x = (SCREEN_WIDTH - text_surface.get_width()) // 2
                text_y = SCREEN_HEIGHT - 70
                screen.blit(text_surface, (text_x, text_y))
            else:
                # Näytä aloitus/odotusteksti
                text_surface = font.render("PUHU, KUN OLET VALMIS", True, (150, 150, 150))
                text_x = (SCREEN_WIDTH - text_surface.get_width()) // 2
                text_y = SCREEN_HEIGHT // 2
                screen.blit(text_surface, (text_x, text_y))
            
            pygame.display.flip()
            
            clock.tick(60)

    finally:
        pygame.quit()
        print("\nOhjelma lopetettu.")
        sys.exit(0)


if __name__ == '__main__':
    nayta_viittomat()